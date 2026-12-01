#!/usr/bin/env python3
"""SecondBrain : service web d'installation et de déverrouillage du coffre.

- Python 3 standard seulement. Tourne en root (cryptsetup, mount) via systemd
  (secondbrain-coffre.service). Écoute UNIQUEMENT sur 127.0.0.1:8446 ; les appareils de
  la famille y accèdent par `tailscale serve` (HTTPS privé du réseau Tailscale).
- États : installing, error, waiting_setup, setting_up, setup_incomplete, locked, running.
- La phrase secrète n'est jamais écrite sur disque, ni dans les journaux, ni dans argv.
"""
import hashlib
import hmac
import html
import http.cookies
import json
import os
import re
import secrets
import shutil
import string
import subprocess
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from words import WORDS  # noqa: E402

GB = 1024 ** 3
HOST, PORT = "127.0.0.1", 8446
CLOUD_DIR = Path(os.environ.get("SB_CLOUD_DIR") or Path(__file__).resolve().parent.parent)
STATE_DIR = Path(os.environ.get("SB_STATE_DIR", "/var/lib/secondbrain"))
CONF_DIR = Path(os.environ.get("SB_CONF_DIR", "/etc/secondbrain"))
DATA_ROOT = Path(os.environ.get("SB_DATA_ROOT", "/srv/secondbrain"))
CONTAINER = Path(os.environ.get("SB_CONTAINER", "/srv/secondbrain.luks"))
MAPPER = "secondbrain"
SETUP_LOG = Path(os.environ.get("SB_SETUP_LOG", "/var/log/secondbrain-setup.log"))
RESERVE_GB, MIN_CONTAINER_GB = 25, 40
MAX_BODY = 16 * 1024
MAX_FAILS, LOCK_SECONDS = 5, 15 * 60
VALID_STATES = {"installing", "error", "waiting_setup", "setting_up", "setup_incomplete", "locked", "running"}


def config_dir():
    return DATA_ROOT / "config"


# --------------------------------------------------------------------------- sous-processus
def run(args, input_bytes=None, timeout=60, env=None):
    """Lance une commande (liste d'arguments, jamais de shell). Ne journalise jamais l'entrée."""
    try:
        return subprocess.run(args, input=input_bytes, capture_output=True, timeout=timeout,
                              env=env, check=False, shell=False)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, b"", b"timeout")
    except OSError as exc:
        return subprocess.CompletedProcess(args, 127, b"", str(exc).encode())


def dc_args(*extra):
    return ["docker", "compose", "--project-directory", str(CLOUD_DIR),
            "-f", str(CLOUD_DIR / "docker-compose.yml"), *extra]


# --------------------------------------------------------------------------- phrase secrète
def suggest_passphrase(n=6, choice=secrets.choice):
    return " ".join(choice(WORDS) for _ in range(n))


def check_passphrase(p1, p2):
    """Retourne None si la phrase est acceptable, sinon un message d'erreur en français."""
    if p1 != p2:
        return "Les deux phrases ne sont pas identiques."
    if len(p1) > 200:
        return "La phrase est trop longue (200 caractères maximum)."
    words = [w for w in re.split(r"[\s\-]+", p1.strip()) if len(w) >= 3]
    if len(p1) >= 20 or len(words) >= 5:
        return None
    return "La phrase est trop courte : au moins 20 caractères, ou 5 mots."


# --------------------------------------------------------------------------- famille
NAME_RE = re.compile(r"^[^\W_]+(?:-[^\W_]+)*$")


def clean_name(raw):
    n = unicodedata.normalize("NFC", (raw or "").strip())
    if not n or len(n) > 30 or not NAME_RE.match(n):
        return None
    return n


def _fold(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().casefold()


def parse_family(adult_raw, child_raw):
    """adult_raw / child_raw : listes de textes saisis. Retourne (adultes, enfants, erreur)."""
    adults, children, seen = [], [], {"ecran"}
    for raw, target in [(r, adults) for r in adult_raw] + [(r, children) for r in child_raw]:
        if not (raw or "").strip():
            continue
        name = clean_name(raw)
        if name is None:
            return [], [], ("Prénom non valable : « %s ». Un seul mot, lettres et tiret seulement." % raw.strip()[:30])
        key = _fold(name)
        if key in seen:
            return [], [], "Le prénom « %s » est en double ou réservé." % name
        seen.add(key)
        target.append(name)
    if not 1 <= len(adults) <= 2:
        return [], [], "Indiquez 1 ou 2 adultes."
    if len(children) > 3:
        return [], [], "3 enfants au maximum."
    return adults, children, None


def make_token(length=32, rng=secrets.choice):
    alphabet = string.ascii_letters + string.digits
    return "".join(rng(alphabet) for _ in range(length))


def build_users(adults, children, token_fn=make_token):
    """Retourne (SB_USERS, SB_FAMILY, personnes). Premier adulte admin, second adulte, enfants,
    puis le jeton « ecran » de l'iMac."""
    people = []
    for i, name in enumerate(adults):
        people.append({"name": name, "role": "admin" if i == 0 else "adulte", "token": token_fn()})
    for name in children:
        people.append({"name": name, "role": "enfant", "token": token_fn()})
    people.append({"name": "ecran", "role": "ecran", "token": token_fn()})
    users = ",".join("%s:%s:%s" % (p["name"], p["role"], p["token"]) for p in people)
    family = ",".join(adults + children)
    return users, family, people


def compute_container_size(free_bytes):
    if free_bytes < MIN_CONTAINER_GB * GB:
        raise ValueError("Pas assez de place sur le disque (%d Go libres, 40 Go minimum)." % (free_bytes // GB))
    size = max(free_bytes - RESERVE_GB * GB, MIN_CONTAINER_GB * GB)
    return size // (1024 * 1024) * (1024 * 1024)


# --------------------------------------------------------------------------- limiteur d'essais
class RateLimiter:
    def __init__(self, path, max_fails=MAX_FAILS, lock_seconds=LOCK_SECONDS, clock=time.time):
        self.path, self.max_fails, self.lock_seconds, self.clock = Path(path), max_fails, lock_seconds, clock
        self.mutex = threading.Lock()

    def _load(self):
        try:
            d = json.loads(self.path.read_text())
            return {"fails": int(d.get("fails", 0)), "until": float(d.get("until", 0))}
        except (OSError, ValueError, TypeError, AttributeError):
            return {"fails": 0, "until": 0.0}

    def _save(self, d):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(d, f)
        os.replace(tmp, self.path)

    def remaining(self):
        """Secondes de blocage restantes (0 = libre)."""
        with self.mutex:
            d = self._load()
            now = self.clock()
            if d["until"] > now:
                return int(d["until"] - now) + 1
            if d["until"]:
                d = {"fails": 0, "until": 0.0}
                self._save(d)
            return 0

    def register_failure(self):
        with self.mutex:
            d = self._load()
            now = self.clock()
            if d["until"] > now:
                return int(d["until"] - now) + 1
            d["fails"] += 1
            if d["fails"] >= self.max_fails:
                d = {"fails": 0, "until": now + self.lock_seconds}
                self._save(d)
                return self.lock_seconds
            self._save(d)
            return 0

    def attempts_left(self):
        with self.mutex:
            return max(0, self.max_fails - self._load()["fails"])

    def register_success(self):
        with self.mutex:
            self._save({"fails": 0, "until": 0.0})


# --------------------------------------------------------------------------- CSRF / en-têtes
HOST_RE = re.compile(r"^(?:[a-z0-9-]+\.)+ts\.net(?::8446)?$|^(?:127\.0\.0\.1|localhost)(?::\d+)?$", re.I)


def new_session_token():
    return secrets.token_urlsafe(32)


def csrf_ok(cookie_value, field_value):
    if not cookie_value or not field_value:
        return False
    return hmac.compare_digest(cookie_value.encode(), field_value.encode())


def origin_ok(headers, public_host=None):
    """Refuse les POST venus d'un autre site.

    « tailscale serve » peut transmettre l'en-tête Host d'origine (nom .ts.net) ou le réécrire
    (127.0.0.1:8446). On accepte donc l'Origin (ou le Referer) s'il correspond à Host, à
    X-Forwarded-Host, ou au nom Tailscale de la machine (port 8446). Tout autre site est refusé.
    """
    host = headers.get("Host", "")
    if not HOST_RE.match(host):
        return False
    src = headers.get("Origin") or headers.get("Referer")
    if not src:
        return False
    origin = urlsplit(src).netloc.lower()
    allowed = {host.lower()}
    fwd = (headers.get("X-Forwarded-Host") or "").split(",")[0].strip().lower()
    if fwd and HOST_RE.match(fwd):
        allowed.add(fwd)
    if public_host:
        allowed.update({public_host.lower(), public_host.lower() + ":8446"})
    return origin in allowed and HOST_RE.match(origin) is not None


def session_hash(token):
    return hashlib.sha256((token or "").encode()).hexdigest()


# --------------------------------------------------------------------------- état
def compute_state(boot_state, container_exists, mounted, marker, setup_running):
    """Fonction pure : déduit l'état affiché."""
    if setup_running:
        return "setting_up"
    if not container_exists:
        return boot_state if boot_state in ("installing", "error") else "waiting_setup"
    if not mounted:
        return "locked"
    return "running" if marker else "setup_incomplete"


def read_boot_state():
    try:
        s = (STATE_DIR / "state").read_text().strip()
    except OSError:
        return "installing"
    return s if s in VALID_STATES else "installing"


def write_state(state):
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_DIR / "state.tmp"
        tmp.write_text(state + "\n")
        os.replace(tmp, STATE_DIR / "state")
    except OSError:
        pass


def container_exists():
    return CONTAINER.exists() and run(["cryptsetup", "isLuks", str(CONTAINER)], timeout=15).returncode == 0


def is_mounted():
    return os.path.ismount(DATA_ROOT)


class Tasks:
    """Une seule tâche longue à la fois (installation, démarrage, redémarrage)."""
    def __init__(self):
        self.lock = threading.Lock()
        self.kind = None
        self.step = ""
        self.error = ""

    def start(self, kind, fn, *args):
        with self.lock:
            if self.kind:
                return False
            self.kind, self.step, self.error = kind, "", ""
        threading.Thread(target=self._wrap, args=(fn, args), daemon=True).start()
        return True

    def _wrap(self, fn, args):
        try:
            fn(self, *args)
        except Exception as exc:  # noqa: BLE001  (message simple pour l'utilisateur)
            self.error = str(exc) or exc.__class__.__name__
        finally:
            with self.lock:
                self.kind = None

    def snapshot(self):
        with self.lock:
            return self.kind, self.step, self.error


TASKS = Tasks()
LIMITER = RateLimiter(STATE_DIR / "ratelimit.json")


def current_state():
    kind, _, _ = TASKS.snapshot()
    marker = (config_dir() / ".setup_done").exists() if is_mounted() else False
    return compute_state(read_boot_state(), container_exists(), is_mounted(), marker, kind == "setup")


_host_cache = {"v": None, "t": 0.0}


_HUB_HOST = {"v": None, "t": 0.0}


def hub_host_cached():
    """Nom Tailscale de la machine, mis en cache 10 minutes (None si indisponible)."""
    import time as _t
    if _HUB_HOST["v"] is None or _t.time() - _HUB_HOST["t"] > 600:
        try:
            _HUB_HOST["v"] = hub_host()
        except Exception:  # Tailscale pas encore prêt
            _HUB_HOST["v"] = None
        _HUB_HOST["t"] = _t.time()
    return _HUB_HOST["v"]


def hub_host():
    now = time.time()
    if _host_cache["v"] and now - _host_cache["t"] < 60:
        return _host_cache["v"]
    r = run(["tailscale", "status", "--json"], timeout=15)
    try:
        name = json.loads(r.stdout or b"{}")["Self"]["DNSName"].rstrip(".").lower()
    except (ValueError, KeyError, TypeError):
        return ""
    if not re.match(r"^(?:[a-z0-9-]+\.)+[a-z0-9-]+$", name):
        return ""
    _host_cache.update(v=name, t=now)
    return name


# --------------------------------------------------------------------------- actions système
def open_and_mount(passphrase):
    """Ouvre le coffre et le monte. Retourne (ok, code, message). code 'bad' = phrase fausse."""
    if not Path("/dev/mapper/" + MAPPER).exists():
        r = run(["cryptsetup", "open", "--key-file=-", str(CONTAINER), MAPPER], input_bytes=passphrase.encode(), timeout=120)
        if r.returncode == 2:
            return False, "bad", "Phrase incorrecte."
        if r.returncode != 0:
            return False, "fail", "Impossible d'ouvrir le coffre (code %d)." % r.returncode
    if not is_mounted():
        r = run(["mount", "-o", "noatime", "/dev/mapper/" + MAPPER, str(DATA_ROOT)], timeout=60)
        if r.returncode != 0:
            return False, "fail", "Impossible de monter le coffre (code %d)." % r.returncode
    return True, "ok", ""


def start_services(task):
    task.step = "Démarrage des services (2 à 5 minutes)"
    env_real = config_dir() / ".env"
    if env_real.exists():
        link = CLOUD_DIR / ".env"
        run(["ln", "-sfn", str(env_real), str(link)], timeout=10)
    run(["systemctl", "start", "docker"], timeout=60)
    r = run(dc_args("up", "-d"), timeout=900)
    if r.returncode != 0:
        raise RuntimeError("Les services n'ont pas démarré (docker compose, code %d)." % r.returncode)
    write_state("running")


def restart_services(task):
    task.step = "Redémarrage des services"
    r = run(dc_args("restart"), timeout=600)
    if r.returncode != 0:
        raise RuntimeError("Le redémarrage a échoué (code %d)." % r.returncode)


def write_secret_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def run_install_script(task):
    """Étape « services » : le script 03 (idempotent). Utilisé aussi pour reprendre après une erreur."""
    task.step = "Installation des services : 10 à 20 minutes"
    fiche = load_fiche()
    env = dict(os.environ)
    env["SB_OLLAMA_BACKGROUND"] = "1"
    if fiche and not (config_dir() / ".env").exists():
        env["SB_USERS_OVERRIDE"] = fiche["users"]
        env["SB_FAMILY_OVERRIDE"] = fiche["family"]
    SETUP_LOG.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(SETUP_LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        with os.fdopen(fd, "ab") as log:
            r = subprocess.run(["bash", str(CLOUD_DIR / "scripts" / "03-demarrer.sh")], env=env,
                               stdout=log, stderr=subprocess.STDOUT, timeout=3 * 3600, check=False)
    except subprocess.TimeoutExpired:
        raise RuntimeError("L'installation est trop longue (3 h).")
    if r.returncode != 0:
        raise RuntimeError("L'installation des services a échoué. Vous pouvez réessayer (journal : %s)." % SETUP_LOG)
    write_secret_file(config_dir() / ".setup_done", time.strftime("%Y-%m-%dT%H:%M:%S\n"))
    write_state("running")


def run_setup(task, passphrase, people, users, family, owner_hash):
    """Crée le coffre LUKS2, le monte, puis lance l'installation des services."""
    cleanup_needed = True
    try:
        task.step = "Création du coffre chiffré"
        size = compute_container_size(shutil.disk_usage("/").free)
        if CONTAINER.exists():
            CONTAINER.unlink()  # reste d'un essai raté (jamais un coffre valide : voir état)
        r = run(["fallocate", "-l", str(size), str(CONTAINER)], timeout=300)
        if r.returncode != 0:
            raise RuntimeError("Impossible de réserver l'espace disque.")
        os.chmod(CONTAINER, 0o600)
        task.step = "Chiffrement du coffre (LUKS2)"
        pw = passphrase.encode()
        r = run(["cryptsetup", "luksFormat", "--type", "luks2", "--cipher", "aes-xts-plain64", "--key-size", "512",
                 "--hash", "sha256", "--pbkdf", "argon2id", "--batch-mode", "--key-file=-", str(CONTAINER)],
                input_bytes=pw, timeout=300)
        if r.returncode != 0:
            raise RuntimeError("Le chiffrement a échoué (code %d)." % r.returncode)
        r = run(["cryptsetup", "open", "--key-file=-", str(CONTAINER), MAPPER], input_bytes=pw, timeout=120)
        if r.returncode != 0:
            raise RuntimeError("Ouverture du coffre impossible (code %d)." % r.returncode)
        del pw
        task.step = "Formatage"
        r = run(["mkfs.ext4", "-q", "-L", "secondbrain-data", "/dev/mapper/" + MAPPER], timeout=600)
        if r.returncode != 0:
            raise RuntimeError("Formatage impossible.")
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        run(["chattr", "+i", str(DATA_ROOT)], timeout=10)  # protège le dossier vide quand le coffre est fermé
        r = run(["mount", "-o", "noatime", "/dev/mapper/" + MAPPER, str(DATA_ROOT)], timeout=60)
        if r.returncode != 0:
            raise RuntimeError("Montage impossible.")
        config_dir().mkdir(parents=True, exist_ok=True)
        os.chmod(config_dir(), 0o700)
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        uuid = run(["cryptsetup", "luksUUID", str(CONTAINER)], timeout=15).stdout.decode().strip()
        (CONF_DIR / "volume.conf").write_text("LUKS_FILE=%s\nLUKS_UUID=%s\n" % (CONTAINER, uuid))
        restic_pw = make_token(40)
        write_secret_file(config_dir() / "restic.pass", restic_pw + "\n")
        write_secret_file(config_dir() / "fiche.json", json.dumps({
            "people": people, "users": users, "family": family, "restic": restic_pw,
            "owner": owner_hash, "host": hub_host()}))
        cleanup_needed = False  # le coffre existe et contient la fiche : on ne le détruit plus
    except Exception:
        if cleanup_needed:
            run(["umount", str(DATA_ROOT)], timeout=30)
            run(["cryptsetup", "close", MAPPER], timeout=30)
            try:
                CONTAINER.unlink()
            except OSError:
                pass
        raise
    write_state("setting_up")
    run_install_script(task)


def load_fiche():
    try:
        return json.loads((config_dir() / "fiche.json").read_text())
    except (OSError, ValueError):
        return None


def finish_fiche():
    """Après lecture : ne garde que les empreintes (SHA-256) des jetons."""
    fiche = load_fiche()
    if not fiche:
        return
    hashes = {p["name"]: hashlib.sha256(p["token"].encode()).hexdigest() for p in fiche["people"]}
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    write_secret_file(CONF_DIR / "tokens.sha256.json", json.dumps(hashes, indent=1))
    try:
        (config_dir() / "fiche.json").unlink()
    except OSError:
        pass


# --------------------------------------------------------------------------- état des services
def parse_compose_ps(text):
    """Accepte une ligne JSON par service, ou un tableau JSON. Retourne [(service, état, santé)]."""
    text = (text or "").strip()
    items = []
    if not text:
        return items
    try:
        data = json.loads(text)
        items = data if isinstance(data, list) else [data]
    except ValueError:
        for line in text.splitlines():
            try:
                items.append(json.loads(line))
            except ValueError:
                continue
    out = []
    for it in items:
        if isinstance(it, dict):
            out.append((str(it.get("Service") or it.get("Name") or "?"), str(it.get("State", "")), str(it.get("Health", ""))))
    return sorted(out)


def service_label(state, health):
    if health == "healthy" or (not health and state == "running"):
        return "ok", "En marche"
    if health == "starting" or state in ("restarting", "created"):
        return "wait", "Démarrage"
    return "bad", "Problème"


def disk_info():
    res = []
    for label, p in (("Coffre (données)", DATA_ROOT), ("Système", Path("/"))):
        try:
            u = shutil.disk_usage(p)
            res.append((label, u.used // GB, u.total // GB))
        except OSError:
            continue
    return res


def last_backup():
    try:
        return (STATE_DIR / "derniere-sauvegarde").read_text().strip()[:25]
    except OSError:
        return ""


# --------------------------------------------------------------------------- pages
CSS = """
body{font-family:system-ui,sans-serif;margin:0;background:#f4f1ea;color:#1b1b1b;font-size:19px;line-height:1.5}
main{max-width:640px;margin:0 auto;padding:16px}
h1{font-size:1.5em;margin:.4em 0}h2{font-size:1.15em;margin-top:1.4em}
.card{background:#fff;border-radius:14px;padding:16px;margin:12px 0;box-shadow:0 1px 4px #0002}
label{display:block;font-weight:600;margin-top:12px}
input[type=text],input[type=password]{width:100%;box-sizing:border-box;font-size:1em;padding:12px;border:2px solid #888;border-radius:10px}
input[type=checkbox]{width:26px;height:26px;vertical-align:middle;margin-right:8px}
.btn,button{display:block;width:100%;box-sizing:border-box;min-height:56px;font-size:1.1em;font-weight:700;border:0;border-radius:12px;
background:#1f6f43;color:#fff;padding:14px;margin-top:14px;text-align:center;text-decoration:none;cursor:pointer}
.btn.alt,button.alt{background:#34495e}
.err{background:#fde7e7;border:2px solid #b00020;border-radius:10px;padding:12px;margin:12px 0}
.ok{color:#1f6f43;font-weight:700}.wait{color:#a86400;font-weight:700}.bad{color:#b00020;font-weight:700}
.sug{font-size:1.2em;font-weight:700;background:#fff8d6;padding:12px;border-radius:10px;word-break:break-word}
.mono{font-family:monospace;word-break:break-all;background:#eee;padding:8px;border-radius:8px}
table{width:100%;border-collapse:collapse}td{padding:6px 4px;border-bottom:1px solid #ddd}
@media print{.noprint{display:none!important}body{background:#fff}.card{box-shadow:none;border:1px solid #000}}
"""


def esc(s):
    return html.escape(str(s), quote=True)


def layout(title, body, nonce, refresh=0, script=""):
    meta = '<meta http-equiv="refresh" content="%d">' % refresh if refresh else ""
    sc = '<script nonce="%s">%s</script>' % (nonce, script) if script else ""
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">%s<title>%s</title>'
            '<style nonce="%s">%s</style></head><body><main>%s</main>%s</body></html>'
            % (meta, esc(title), nonce, CSS, body, sc))


def hidden(csrf):
    return '<input type="hidden" name="csrf" value="%s">' % esc(csrf)


def page_message(title, text, nonce, refresh=0, error=""):
    err = '<div class="err">%s</div>' % esc(error) if error else ""
    return layout(title, "<h1>%s</h1>%s<div class=card><p>%s</p></div>" % (esc(title), err, esc(text)), nonce, refresh)


def page_setup(csrf, nonce, suggestion, error="", values=None):
    v = values or {}

    def val(k):
        return esc(v.get(k, ""))
    err = '<div class="err">%s</div>' % esc(error) if error else ""
    adult_rows = "".join('<label for=a%d>Adulte %d%s</label><input type=text id=a%d name=adulte%d value="%s" maxlength=30>'
                         % (i, i, " (obligatoire)" if i == 1 else " (facultatif)", i, i, val("adulte%d" % i)) for i in (1, 2))
    child_rows = "".join('<label for=e%d>Enfant %d (facultatif)</label><input type=text id=e%d name=enfant%d value="%s" maxlength=30>'
                         % (i, i, i, i, val("enfant%d" % i)) for i in (1, 2, 3))
    body = ("<h1>Installer SecondBrain</h1>" + err +
            "<form method=post action=/setup autocomplete=off>" + hidden(csrf) +
            "<div class=card><h2>1. Votre phrase secrète</h2>"
            "<p>Elle protège tous vos documents. <b>Sans elle, rien ne peut être récupéré.</b> Personne ne peut la retrouver pour vous.</p>"
            "<p>Idée de phrase (6 mots tirés au hasard) :</p><div class=sug id=sug>%s</div>"
            "<button type=button class=alt id=usesug>Utiliser cette idée</button>"
            "<label for=p1>Phrase secrète (20 caractères ou 5 mots minimum)</label><input type=password id=p1 name=phrase autocomplete=new-password>"
            "<label for=p2>Écrivez-la encore une fois</label><input type=password id=p2 name=phrase2 autocomplete=new-password>"
            "<label><input type=checkbox name=papier value=1 required> J'ai écrit ma phrase sur papier</label>"
            "<p><b>Écrivez-la sur papier MAINTENANT, avant de cliquer sur Installer.</b></p></div>"
            "<div class=card><h2>2. La famille (prénoms, un seul mot)</h2>%s%s</div>"
            "<button type=submit>Installer</button></form>" % (esc(suggestion), adult_rows, child_rows))
    script = ("document.getElementById('usesug').addEventListener('click',function(){var s=document.getElementById('sug').textContent;"
              "document.getElementById('p1').value=s;document.getElementById('p2').value=s;});")
    return layout("Installer SecondBrain", body, nonce, script=script)


def page_unlock(csrf, nonce, error="", locked_for=0, left=MAX_FAILS):
    err = '<div class="err">%s</div>' % esc(error) if error else ""
    if locked_for:
        body = ("<h1>Coffre verrouillé</h1>" + err +
                "<div class=card><p>Trop d'essais. Réessayez dans %d minute(s).</p></div>" % (locked_for // 60 + 1))
    else:
        body = ("<h1>Déverrouiller le coffre</h1>" + err +
                "<div class=card><p>Le serveur a redémarré. Entrez votre phrase secrète pour rouvrir vos documents.</p>"
                "<form method=post action=/deverrouiller autocomplete=off>" + hidden(csrf) +
                "<label for=p>Phrase secrète</label><input type=password id=p name=phrase autocomplete=current-password>"
                "<button type=submit>Déverrouiller</button></form>"
                "<p>Essais restants avant blocage : %d.</p></div>" % left)
    return layout("Déverrouiller", body, nonce)


def page_status(csrf, nonce, services, disks, backup, host, task, fiche_pending):
    rows = ""
    for name, state, health in services:
        cls, txt = service_label(state, health)
        rows += "<tr><td>%s</td><td class=%s>%s</td></tr>" % (esc(name), cls, txt)
    if not rows:
        rows = "<tr><td>Aucun service trouvé.</td><td></td></tr>"
    drows = "".join("<tr><td>%s</td><td>%d Go utilisés sur %d Go</td></tr>" % (esc(a), b, c) for a, b, c in disks)
    kind, step, error = task
    note = '<div class=card><b>En cours :</b> %s</div>' % esc(step or "tâche") if kind else ""
    err = '<div class="err">%s</div>' % esc(error) if error else ""
    fiche = '<div class=card>La fiche de secours attend sur l\'appareil qui a lancé l\'installation.</div>' if fiche_pending else ""
    link = '<a class=btn href="https://%s/">Ouvrir SecondBrain</a>' % esc(host) if host else ""
    body = ("<h1>SecondBrain fonctionne</h1>" + err + note + fiche + link +
            "<div class=card><h2>Services</h2><table>%s</table></div>" % rows +
            "<div class=card><h2>Espace disque</h2><table>%s</table></div>" % drows +
            "<div class=card><h2>Dernière sauvegarde</h2><p>%s</p></div>"
            % (esc(backup) if backup else "Aucune sauvegarde pour l'instant.") +
            "<form method=post action=/redemarrer>" + hidden(csrf) +
            "<button type=submit class=alt>Redémarrer les services</button></form>")
    return layout("État", body, nonce, refresh=30 if kind else 0)


def page_fiche(csrf, nonce, fiche):
    host = fiche.get("host") or "(adresse introuvable)"
    cards = ""
    for p in fiche["people"]:
        if p["role"] == "ecran":
            url = "https://%s/#/aujourdhui?kiosk=1&token=%s" % (host, p["token"])
            title, btn = "Écran de l'iMac", ""
        else:
            url = "https://%s/#/aujourdhui?token=%s" % (host, p["token"])
            title = p["name"]
            btn = '<a class="btn noprint" href="%s">Ouvrir sur ce téléphone</a>' % esc(url)
        cards += "<div class=card><h2>%s</h2><div class=mono>%s</div>%s</div>" % (esc(title), esc(url), btn)
    body = ("<h1>Fiche de secours</h1>"
            "<div class=card><b>Cette page ne s'affiche qu'une fois.</b> Imprimez-la ou notez tout sur papier, puis cliquez sur « J'ai tout noté ».</div>"
            "<div class=card><h2>Phrase secrète du coffre</h2><p>Celle que vous avez écrite sur papier. Elle n'est pas affichée ici, par sécurité.</p></div>"
            "<div class=card><h2>Mot de passe des sauvegardes (restic)</h2><div class=mono>%s</div></div>" % esc(fiche["restic"]) +
            "<h2>Liens personnels (un par personne, ne les partagez pas)</h2>" + cards +
            '<button class="alt noprint" type=button id=prt>Imprimer</button>'
            '<form method=post action=/fiche/terminer class=noprint>' + hidden(csrf) +
            "<label><input type=checkbox name=note value=1 required> J'ai tout noté</label>"
            "<button type=submit>J'ai tout noté, terminer</button></form>")
    return layout("Fiche de secours", body, nonce, script="document.getElementById('prt').addEventListener('click',function(){window.print();});")


# --------------------------------------------------------------------------- serveur HTTP
class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "sb-coffre"
    sys_version = ""

    def log_message(self, *args):  # rien dans les journaux : ni chemins ni données
        pass

    # --- utilitaires
    def cookie(self):
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            return ""
        m = jar.get("sb_session")
        return m.value if m else ""

    def send(self, status, content, session, new_session, nonce, extra=None):
        data = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'nonce-%s'; script-src 'nonce-%s'; form-action 'self'; "
                         "base-uri 'none'; frame-ancestors 'none'" % (nonce, nonce))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Strict-Transport-Security", "max-age=31536000")
        if new_session:
            secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            self.send_header("Set-Cookie", "sb_session=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=604800%s" % (session, secure))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, where, session, new_session):
        nonce = secrets.token_urlsafe(12)
        self.send(303, "", session, new_session, nonce, {"Location": where})

    def ctx(self):
        session = self.cookie()
        new = not session or len(session) > 100
        if new:
            session = new_session_token()
        return session, new, secrets.token_urlsafe(12)

    # --- GET
    def do_GET(self):
        session, new, nonce = self.ctx()
        if not HOST_RE.match(self.headers.get("Host", "")):
            return self.send(400, page_message("Adresse refusée", "Utilisez l'adresse https://secondbrain.….ts.net:8446", nonce), session, new, nonce)
        path = urlsplit(self.path).path
        state = current_state()
        fiche = load_fiche() if state in ("running", "setup_incomplete") else None
        mine = bool(fiche) and hmac.compare_digest(fiche.get("owner", ""), session_hash(self.cookie()))
        if path == "/fiche" and mine:
            return self.send(200, page_fiche(session, nonce, fiche), session, new, nonce)
        if path == "/" and state == "running" and mine:
            return self.redirect("/fiche", session, new)
        if path not in ("/", "/fiche"):
            return self.send(404, page_message("Page introuvable", "Retournez à l'accueil.", nonce), session, new, nonce)
        self.send(200, self.render_state(state, session, nonce, bool(fiche) and not mine), session, new, nonce)

    def render_state(self, state, session, nonce, fiche_pending=False, error="", values=None):
        kind, step, task_error = TASKS.snapshot()
        error = error or task_error
        if state == "installing":
            return page_message("Installation en cours", "Le serveur se prépare (15 à 20 minutes après sa création). Cette page se met à jour toute seule.", nonce, refresh=15)
        if state == "error":
            try:
                msg = (STATE_DIR / "error.txt").read_text()[:300]
            except OSError:
                msg = ""
            return page_message("Un problème est survenu", "La préparation du serveur a échoué. " + msg, nonce, error="Voir /var/log/secondbrain-init.log")
        if state == "waiting_setup":
            return page_setup(session, nonce, suggest_passphrase(), error, values)
        if state == "setting_up":
            return page_message("Installation en cours", "Étape : %s. Ne fermez pas le serveur. Cette page se met à jour toute seule." % (step or "préparation"), nonce, refresh=10)
        if state == "setup_incomplete":
            if kind:
                return page_message("Reprise de l'installation", "Étape : %s." % step, nonce, refresh=10)
            err = '<div class="err">%s</div>' % esc(error) if error else ""
            body = ("<h1>Installation à terminer</h1>" + err + "<div class=card><p>Le coffre est ouvert mais l'installation des services n'est pas terminée.</p>"
                    "<form method=post action=/reprendre>" + hidden(session) + "<button type=submit>Reprendre l'installation</button></form></div>")
            return layout("Reprise", body, nonce)
        if state == "locked":
            if kind:
                return page_message("Démarrage", "Étape : %s." % step, nonce, refresh=10)
            return page_unlock(session, nonce, error, LIMITER.remaining(), LIMITER.attempts_left())
        services = parse_compose_ps(run(dc_args("ps", "--all", "--format", "json"), timeout=30).stdout.decode(errors="replace"))
        return page_status(session, nonce, services, disk_info(), last_backup(), hub_host(), (kind, step, error), fiche_pending)

    # --- POST
    def read_form(self):
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return None, 411
        if n < 0 or n > MAX_BODY:
            return None, 413
        if not self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
            return None, 415
        raw = self.rfile.read(n).decode("utf-8", errors="replace")
        form = {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True, max_num_fields=30).items()}
        return form, 200

    def do_POST(self):
        session, new, nonce = self.ctx()

        def fail(code, text):
            self.send(code, page_message("Requête refusée", text, nonce), session, new, nonce)
        if not origin_ok(self.headers, public_host=hub_host_cached()):
            return fail(403, "Origine non autorisée.")
        form, code = self.read_form()
        if form is None:
            return fail(code, "Formulaire invalide.")
        if new or not csrf_ok(self.cookie(), form.get("csrf", "")):
            return fail(403, "Session expirée. Rechargez la page et recommencez.")
        path = urlsplit(self.path).path
        state = current_state()
        if path == "/setup" and state == "waiting_setup":
            return self.post_setup(form, session, new, nonce)
        if path == "/deverrouiller" and state == "locked":
            return self.post_unlock(form, session, new, nonce)
        if path == "/reprendre" and state == "setup_incomplete":
            TASKS.start("services", run_install_script)
            return self.redirect("/", session, new)
        if path == "/redemarrer" and state == "running":
            TASKS.start("restart", restart_services)
            return self.redirect("/", session, new)
        if path == "/fiche/terminer" and state in ("running", "setup_incomplete") and form.get("note") == "1":
            fiche = load_fiche()
            if fiche and hmac.compare_digest(fiche.get("owner", ""), session_hash(session)):
                finish_fiche()
            return self.redirect("/", session, new)
        fail(400, "Action impossible dans l'état actuel.")

    def post_setup(self, form, session, new, nonce):
        def again(msg):
            self.send(200, page_setup(session, nonce, suggest_passphrase(), msg, form), session, new, nonce)
        if form.get("papier") != "1":
            return again("Cochez « J'ai écrit ma phrase sur papier » avant d'installer.")
        phrase = form.get("phrase", "")
        err = check_passphrase(phrase, form.get("phrase2", ""))
        if err:
            return again(err)
        adults, children, err = parse_family([form.get("adulte1", ""), form.get("adulte2", "")],
                                             [form.get("enfant%d" % i, "") for i in (1, 2, 3)])
        if err:
            return again(err)
        users, family, people = build_users(adults, children)
        if not TASKS.start("setup", run_setup, phrase, people, users, family, session_hash(session)):
            return again("Une installation est déjà en cours.")
        self.redirect("/", session, new)

    def post_unlock(self, form, session, new, nonce):
        def show(msg):
            self.send(200, page_unlock(session, nonce, msg, LIMITER.remaining(), LIMITER.attempts_left()), session, new, nonce)
        if LIMITER.remaining():
            return show("")
        phrase = form.get("phrase", "")
        if not phrase or len(phrase) > 200:
            return show("Entrez votre phrase secrète.")
        ok, code, msg = open_and_mount(phrase)
        if not ok:
            if code == "bad":
                LIMITER.register_failure()
                return show("Phrase incorrecte.")
            return show(msg)
        LIMITER.register_success()
        if (config_dir() / ".setup_done").exists():
            TASKS.start("start", start_services)
        self.redirect("/", session, new)


def main():
    write_state(read_boot_state())
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
