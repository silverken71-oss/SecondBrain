#!/usr/bin/env bash
# Étape 0 (sans terminal) : prépare le serveur Ubuntu 24.04 au premier démarrage, sans aucune question.
# Lancé par oracle-init.sh (cloud-init, root) avec TS_AUTHKEY dans l'environnement. Idempotent.
#
# Pare-feu - choix retenus :
#  * On NE modifie PAS les règles iptables fournies par Oracle (/etc/iptables/rules.v4) et on
#    n'installe PAS ufw : Oracle déconseille de les remplacer sur ses images Ubuntu (risque de
#    machine qui ne redémarre plus). Ces règles laissent passer SSH (22) et le trafic déjà établi.
#  * Tailscale ajoute ses propres règles (chaîne ts-input) pour l'interface tailscale0.
#  * Tous les services (Hub, Nextcloud...) écoutent seulement sur 127.0.0.1 et passent par
#    « tailscale serve » : rien n'est joignable depuis Internet.
#  * SSH (22) reste l'accès de secours, uniquement avec la clé téléchargée chez Oracle.
# États écrits dans /var/lib/secondbrain/state : installing | error | waiting_setup
# (puis setting_up, setup_incomplete, locked, running par secondbrain-coffre).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

STATE_DIR=/var/lib/secondbrain
mkdir -p "$STATE_DIR"
chmod 755 "$STATE_DIR"
set_state() { printf '%s\n' "$1" >"$STATE_DIR/state.tmp" && mv "$STATE_DIR/state.tmp" "$STATE_DIR/state"; }
case "$(cat "$STATE_DIR/state" 2>/dev/null || true)" in
  ""|installing|error) set_state installing ;;
esac
on_error() {
  printf 'Échec ligne %s de 00-bootstrap.sh. Voir /var/log/secondbrain-init.log\n' "$1" >"$STATE_DIR/error.txt"
  set_state error
}
trap 'on_error $LINENO' ERR

export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
APT=(apt-get -y -o Dpkg::Options::=--force-confold -o Dpkg::Options::=--force-confdef)
KEY="${TS_AUTHKEY:-}"
unset TS_AUTHKEY

[ -r /etc/os-release ] || die "Système inconnu."
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = "ubuntu" ] || die "Ubuntu attendu (trouvé : ${ID:-?})."
CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
ARCH="$(dpkg --print-architecture)"
log "Ubuntu ${VERSION_ID:-?} ($CODENAME, $ARCH)"

log "Paquets de base"
"${APT[@]}" update
"${APT[@]}" upgrade
"${APT[@]}" install ca-certificates curl gnupg cryptsetup openssl restic \
  unattended-upgrades apt-listchanges jq e2fsprogs util-linux python3 perl-base

install -m 0755 -d /etc/apt/keyrings

log "Tailscale (dépôt officiel)"
if ! command -v tailscale >/dev/null 2>&1; then
  curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/$CODENAME.noarmor.gpg" -o /usr/share/keyrings/tailscale-archive-keyring.gpg
  curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/$CODENAME.tailscale-keyring.list" -o /etc/apt/sources.list.d/tailscale.list
  "${APT[@]}" update
  "${APT[@]}" install tailscale
fi
systemctl enable --now tailscaled

if tailscale ip -4 >/dev/null 2>&1; then
  log "Tailscale déjà connecté : $(tailscale ip -4 | head -n1)"
else
  case "$KEY" in
    tskey-*) ;;
    *) printf 'Clé Tailscale absente ou non remplacée dans oracle-init.sh.\n' >"$STATE_DIR/error.txt"
       set_state error; die "Clé Tailscale invalide." ;;
  esac
  log "Connexion à Tailscale"
  tailscale up --authkey "$KEY" --ssh --hostname secondbrain >/dev/null
fi

# --- La clé ne doit plus traîner : remplacée (même longueur) dans les copies de cloud-init et les journaux ---
if [ -n "$KEY" ]; then
  export SB_KEY="$KEY"
  { grep -rlF -- "$KEY" /var/lib/cloud /var/log/cloud-init.log /var/log/cloud-init-output.log 2>/dev/null || true; } |
    while IFS= read -r f; do
      perl -pi -e 'BEGIN{$k=$ENV{SB_KEY}} s/\Q$k\E/"x" x length($k)/ge' "$f" || true
    done
  unset SB_KEY KEY
  log "Clé Tailscale effacée du disque et des journaux."
fi
rm -f "$STATE_DIR/error.txt"

log "Service web d'installation (secondbrain-coffre, 127.0.0.1:8446)"
cat >/etc/systemd/system/secondbrain-coffre.service <<UNIT
[Unit]
Description=SecondBrain - installation et déverrouillage du coffre (page web)
After=network-online.target tailscaled.service
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 -I $CLOUD_DIR/unlock/unlock.py
Restart=always
RestartSec=3
NoNewPrivileges=yes
# Pas de ProtectSystem/PrivateTmp : le montage du coffre doit rester visible pour tout le système.

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now secondbrain-coffre.service

log "HTTPS Tailscale pour la page d'installation (port 8446)"
served=0
for _ in $(seq 1 60); do
  if tailscale serve --bg --https=8446 http://127.0.0.1:8446 >/dev/null 2>&1; then served=1; break; fi
  sleep 30   # l'option « HTTPS Certificates » de Tailscale n'est peut-être pas encore activée
done
if [ "$served" -ne 1 ]; then
  printf 'tailscale serve impossible : activez HTTPS Certificates dans la console Tailscale (DNS), puis redémarrez le serveur.\n' >"$STATE_DIR/error.txt"
  set_state error
  die "tailscale serve a échoué."
fi

log "Mises à jour de sécurité automatiques (jamais de redémarrage seul)"
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
CONF
printf 'Unattended-Upgrade::Automatic-Reboot "false";\n' >/etc/apt/apt.conf.d/52secondbrain-pas-de-reboot
systemctl enable --now unattended-upgrades >/dev/null 2>&1 || true

log "Docker (dépôt officiel)"
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$ARCH signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $CODENAME stable" \
    >/etc/apt/sources.list.d/docker.list
  "${APT[@]}" update
  "${APT[@]}" install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker

if [ "$(cat "$STATE_DIR/state")" = installing ]; then set_state waiting_setup; fi
log "Terminé : ouvrez https://secondbrain.<votre-reseau>.ts.net:8446 depuis un appareil Tailscale."
