"""Tests de la logique pure d'unlock.py (sous-processus simulés). Lancer : python3 -m pytest -q"""
import http.client
import json
import subprocess
import threading
from http.server import ThreadingHTTPServer

import pytest

import unlock
from words import WORDS

PW = "ma phrase secrete de test numero un"


def cp(rc=0, out=b""):
    return subprocess.CompletedProcess([], rc, out, b"")


# ---- mots et phrase
def test_words_list():
    assert len(WORDS) >= 300 and len(set(WORDS)) == len(WORDS)
    assert all(w.isascii() and w.islower() and w.isalpha() for w in WORDS)


def test_suggestion_six_words():
    s = unlock.suggest_passphrase()
    parts = s.split(" ")
    assert len(parts) == 6 and all(p in WORDS for p in parts)


@pytest.mark.parametrize("p1,p2,ok", [
    ("a" * 20, "a" * 20, True),
    ("a" * 19, "a" * 19, False),
    ("un deux trois quatre cinq", "un deux trois quatre cinq", True),
    ("un de tro qu", "un de tro qu", False),
    ("a" * 20, "a" * 21, False),
    ("a" * 201, "a" * 201, False),
    ("", "", False),
])
def test_passphrase_rules(p1, p2, ok):
    assert (unlock.check_passphrase(p1, p2) is None) is ok


# ---- famille
def test_parse_family_ok():
    a, c, err = unlock.parse_family(["Geoffroy", "Marie"], ["Léa", "", "Jean-Paul"])
    assert err is None and a == ["Geoffroy", "Marie"] and c == ["Léa", "Jean-Paul"]


@pytest.mark.parametrize("adults,children", [
    ([""], []), (["Anne"], ["Anne"]),
    (["Anne"], ["ECRAN"]), (["Anne"], ["a:b"]), (["Anne"], ["x,y"]), (["Anne"], ["a b"]),
    (["Anne"], ["E1", "E2", "E3", "E4"]),
])
def test_parse_family_errors(adults, children):
    adults = adults + [""] * (2 - len(adults))
    assert unlock.parse_family(adults, children)[2] is not None


def test_build_users():
    n = iter(["t1", "t2", "t3", "t4", "t5"])
    users, family, people = unlock.build_users(["Anne", "Paul"], ["Léa", "Tom"], lambda: next(n))
    assert users == "Anne:admin:t1,Paul:adulte:t2,Léa:enfant:t3,Tom:enfant:t4,ecran:ecran:t5"
    assert family == "Anne,Paul,Léa,Tom"
    assert [p["role"] for p in people] == ["admin", "adulte", "enfant", "enfant", "ecran"]


def test_build_users_one_adult_tokens_random():
    users, family, people = unlock.build_users(["Anne"], [])
    assert len(people) == 2 and people[0]["role"] == "admin"
    assert len({p["token"] for p in people}) == 2 and all(len(p["token"]) == 32 and p["token"].isalnum() for p in people)


def test_container_size():
    gb = unlock.GB
    assert unlock.compute_container_size(190 * gb) == 165 * gb
    assert unlock.compute_container_size(50 * gb) == 40 * gb
    with pytest.raises(ValueError):
        unlock.compute_container_size(39 * gb)


# ---- limiteur d'essais
def test_rate_limiter(tmp_path):
    t = [1000.0]
    rl = unlock.RateLimiter(tmp_path / "rl.json", clock=lambda: t[0])
    for _ in range(4):
        assert rl.register_failure() == 0
    assert rl.remaining() == 0 and rl.attempts_left() == 1
    assert rl.register_failure() == 900          # 5e échec : blocage
    assert rl.remaining() > 0
    # persistance : un nouvel objet relit le fichier
    rl2 = unlock.RateLimiter(tmp_path / "rl.json", clock=lambda: t[0])
    assert rl2.remaining() > 0
    t[0] += 901
    assert rl2.remaining() == 0 and rl2.attempts_left() == 5
    assert oct((tmp_path / "rl.json").stat().st_mode & 0o777) == "0o600"


def test_rate_limiter_success_resets(tmp_path):
    rl = unlock.RateLimiter(tmp_path / "rl.json")
    rl.register_failure(); rl.register_failure()
    rl.register_success()
    assert rl.attempts_left() == 5


# ---- CSRF / origine
def test_csrf():
    assert unlock.csrf_ok("abc", "abc")
    assert not unlock.csrf_ok("abc", "abd")
    assert not unlock.csrf_ok("", "")
    assert not unlock.csrf_ok("abc", "")


H = "secondbrain.tail1234.ts.net:8446"


@pytest.mark.parametrize("headers,ok", [
    ({"Host": H, "Origin": "https://" + H}, True),
    ({"Host": H, "Referer": "https://" + H + "/"}, True),
    ({"Host": H, "Origin": "https://evil.example"}, False),
    ({"Host": H}, False),
    ({"Host": "evil.example", "Origin": "https://evil.example"}, False),
    ({"Host": "127.0.0.1:8446", "Origin": "http://127.0.0.1:8446"}, True),
])
def test_origin(headers, ok):
    assert unlock.origin_ok(headers) is ok


# ---- machine d'états
@pytest.mark.parametrize("args,expected", [
    (("installing", False, False, False, False), "installing"),
    (("error", False, False, False, False), "error"),
    (("waiting_setup", False, False, False, False), "waiting_setup"),
    (("running", False, False, False, False), "waiting_setup"),
    (("waiting_setup", True, False, False, False), "locked"),
    (("running", True, True, False, False), "setup_incomplete"),
    (("running", True, True, True, False), "running"),
    (("waiting_setup", False, False, False, True), "setting_up"),
    (("waiting_setup", True, True, False, True), "setting_up"),
])
def test_compute_state(args, expected):
    assert unlock.compute_state(*args) == expected


# ---- docker compose ps
def test_parse_compose_ps_lines_and_array():
    lines = '{"Service":"hub","State":"running","Health":"healthy"}\n{"Service":"ollama","State":"running","Health":""}\n'
    assert unlock.parse_compose_ps(lines) == [("hub", "running", "healthy"), ("ollama", "running", "")]
    arr = json.dumps([{"Service": "ntfy", "State": "exited", "Health": ""}])
    assert unlock.parse_compose_ps(arr) == [("ntfy", "exited", "")]
    assert unlock.parse_compose_ps("") == [] and unlock.parse_compose_ps("pas du json") == []
    assert unlock.service_label("running", "healthy")[0] == "ok"
    assert unlock.service_label("running", "starting")[0] == "wait"
    assert unlock.service_label("exited", "")[0] == "bad"


# ---- sous-processus simulés
def test_open_wrong_passphrase_uses_stdin_only(monkeypatch):
    calls = []
    monkeypatch.setattr(unlock, "run", lambda a, input_bytes=None, **k: (calls.append((a, input_bytes)), cp(2))[1])
    monkeypatch.setattr(unlock.Path, "exists", lambda self: False)
    ok, code, _ = unlock.open_and_mount(PW)
    assert (ok, code) == (False, "bad")
    args, stdin = calls[0]
    assert stdin == PW.encode() and not any(PW in str(x) for x in args) and "--key-file=-" in args


def test_open_and_mount_ok(monkeypatch):
    calls = []
    monkeypatch.setattr(unlock, "run", lambda a, input_bytes=None, **k: (calls.append(a), cp(0))[1])
    monkeypatch.setattr(unlock.Path, "exists", lambda self: False)
    monkeypatch.setattr(unlock, "is_mounted", lambda: False)
    assert unlock.open_and_mount(PW)[0] is True
    assert calls[0][0] == "cryptsetup" and calls[1][0] == "mount"


def test_run_setup_commands(monkeypatch, tmp_path):
    data, container = tmp_path / "srv", tmp_path / "c.luks"
    monkeypatch.setattr(unlock, "DATA_ROOT", data)
    monkeypatch.setattr(unlock, "CONTAINER", container)
    monkeypatch.setattr(unlock, "CONF_DIR", tmp_path / "etc")
    monkeypatch.setattr(unlock, "STATE_DIR", tmp_path / "var")
    monkeypatch.setattr(unlock.shutil, "disk_usage", lambda p: type("U", (), {"free": 100 * unlock.GB})())
    monkeypatch.setattr(unlock, "hub_host", lambda: "secondbrain.t.ts.net")
    installed = []
    monkeypatch.setattr(unlock, "run_install_script", lambda task: installed.append(1))
    calls = []

    def fake(args, input_bytes=None, **k):
        calls.append((list(args), input_bytes))
        if args[0] == "fallocate":
            container.write_bytes(b"")
        if args[:2] == ["cryptsetup", "luksUUID"]:
            return cp(0, b"uuid-1234\n")
        return cp(0)
    monkeypatch.setattr(unlock, "run", fake)
    users, family, people = unlock.build_users(["Anne"], [])
    unlock.run_setup(unlock.Tasks(), PW, people, users, family, "ownerhash")
    names = [c[0][0] if c[0][0] != "cryptsetup" else "cryptsetup " + c[0][1] for c in calls]
    assert names[:5] == ["fallocate", "cryptsetup luksFormat", "cryptsetup open", "mkfs.ext4", "chattr"]
    assert all(PW not in " ".join(a) for a, _ in calls)                      # jamais dans argv
    assert [i for a, i in calls if i] == [PW.encode(), PW.encode()]            # seulement via stdin
    assert "luks2" in calls[1][0] and "--batch-mode" in calls[1][0]
    assert installed == [1]
    fiche = json.loads((data / "config" / "fiche.json").read_text())
    assert fiche["users"] == users and fiche["owner"] == "ownerhash" and PW not in json.dumps(fiche)
    assert "LUKS_FILE=" in (tmp_path / "etc" / "volume.conf").read_text()


def test_run_setup_cleans_up_on_failure(monkeypatch, tmp_path):
    container = tmp_path / "c.luks"
    monkeypatch.setattr(unlock, "CONTAINER", container)
    monkeypatch.setattr(unlock, "DATA_ROOT", tmp_path / "srv")
    monkeypatch.setattr(unlock.shutil, "disk_usage", lambda p: type("U", (), {"free": 100 * unlock.GB})())
    calls = []

    def fake(args, input_bytes=None, **k):
        calls.append(args[0] + " " + args[1])
        if args[0] == "fallocate":
            container.write_bytes(b"")
        return cp(1) if args[1] == "luksFormat" else cp(0)
    monkeypatch.setattr(unlock, "run", fake)
    with pytest.raises(RuntimeError):
        unlock.run_setup(unlock.Tasks(), PW, [], "", "", "o")
    assert not container.exists()


def test_finish_fiche_keeps_only_hashes(monkeypatch, tmp_path):
    monkeypatch.setattr(unlock, "DATA_ROOT", tmp_path / "srv")
    monkeypatch.setattr(unlock, "CONF_DIR", tmp_path / "etc")
    users, family, people = unlock.build_users(["Anne"], [])
    unlock.write_secret_file(unlock.config_dir() / "fiche.json", json.dumps({"people": people}))
    unlock.finish_fiche()
    assert not (unlock.config_dir() / "fiche.json").exists()
    saved = (tmp_path / "etc" / "tokens.sha256.json").read_text()
    assert people[0]["token"] not in saved and len(json.loads(saved)["Anne"]) == 64


# ---- HTTP de bout en bout (état simulé)
@pytest.fixture
def server(monkeypatch, tmp_path):
    monkeypatch.setattr(unlock, "STATE_DIR", tmp_path / "var")
    monkeypatch.setattr(unlock, "DATA_ROOT", tmp_path / "srv")
    monkeypatch.setattr(unlock, "current_state", lambda: "waiting_setup")
    started = []
    monkeypatch.setattr(unlock.TASKS, "start", lambda *a: (started.append(a), True)[1])
    srv = ThreadingHTTPServer(("127.0.0.1", 0), unlock.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, started
    srv.shutdown()


def _req(srv, method, path, body=None, headers=None):
    port = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Host": "127.0.0.1:%d" % port}
    h.update(headers or {})
    c.request(method, path, body=body, headers=h)
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read().decode()


def test_http_get_headers_and_cookie(server):
    srv, _ = server
    status, hdr, body = _req(srv, "GET", "/")
    assert status == 200 and "Installer" in body and "sb_session=" in hdr["Set-Cookie"]
    assert "HttpOnly" in hdr["Set-Cookie"] and "SameSite=Strict" in hdr["Set-Cookie"]
    assert "default-src 'none'" in hdr["Content-Security-Policy"] and hdr["X-Frame-Options"] == "DENY"
    assert hdr["Cache-Control"] == "no-store"
    status, _, _ = _req(srv, "GET", "/", headers={"Host": "evil.example"})
    assert status == 400


def _post(srv, fields, origin=True, csrf_ok=True):
    _, hdr, body = _req(srv, "GET", "/")
    sess = hdr["Set-Cookie"].split(";")[0].split("=", 1)[1]
    from urllib.parse import urlencode
    f = dict(fields, csrf=sess if csrf_ok else "mauvais")
    port = srv.server_address[1]
    h = {"Cookie": "sb_session=" + sess, "Content-Type": "application/x-www-form-urlencoded"}
    if origin:
        h["Origin"] = "http://127.0.0.1:%d" % port
    return _req(srv, "POST", "/setup", urlencode(f), h)


GOOD = {"phrase": PW, "phrase2": PW, "papier": "1", "adulte1": "Anne", "adulte2": "", "enfant1": "Léa"}


def test_http_post_rejections(server):
    srv, started = server
    assert _post(srv, GOOD, origin=False)[0] == 403
    assert _post(srv, GOOD, csrf_ok=False)[0] == 403
    status, _, body = _post(srv, dict(GOOD, papier=""))
    assert status == 200 and "sur papier" in body
    status, _, body = _post(srv, dict(GOOD, phrase2="autre"))
    assert "pas identiques" in body and PW not in body
    assert started == []
    port = srv.server_address[1]
    big = "x=" + "a" * 20000
    assert _req(srv, "POST", "/setup", big, {"Origin": "http://127.0.0.1:%d" % port,
                                              "Content-Type": "application/x-www-form-urlencoded"})[0] == 413


def test_http_post_ok_starts_setup(server):
    srv, started = server
    status, hdr, _ = _post(srv, GOOD)
    assert status == 303 and hdr["Location"] == "/"
    assert started and started[0][0] == "setup" and started[0][2] == PW


def test_origin_ok_when_proxy_rewrites_host():
    from unlock import origin_ok
    h = {"Host": "127.0.0.1:8446", "Origin": "https://secondbrain.tail1234.ts.net:8446"}
    assert origin_ok(h, public_host="secondbrain.tail1234.ts.net")
    assert not origin_ok(h, public_host=None)
    assert not origin_ok({"Host": "127.0.0.1:8446", "Origin": "https://evil.example"}, public_host="secondbrain.tail1234.ts.net")
    assert origin_ok({"Host": "127.0.0.1:8446", "X-Forwarded-Host": "secondbrain.tail1234.ts.net:8446",
                      "Origin": "https://secondbrain.tail1234.ts.net:8446"})
