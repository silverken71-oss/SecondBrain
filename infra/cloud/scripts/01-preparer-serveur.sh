#!/usr/bin/env bash
# Étape 1 : prépare le serveur Ubuntu 24.04 (arm64 ou x86).
# Mises à jour automatiques, Docker (dépôt officiel), Tailscale (dépôt officiel),
# pare-feu ufw (tout est fermé sauf Tailscale), restic.
# Idempotent : on peut le relancer.
# Usage : sudo ./01-preparer-serveur.sh [--fermer-ssh]
#   --fermer-ssh : retire la règle SSH (port 22) ouverte sur Internet.
#                  À faire seulement quand « ssh <machine> » marche via Tailscale.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

FERMER_SSH=0
[ "${1:-}" = "--fermer-ssh" ] && FERMER_SSH=1

export DEBIAN_FRONTEND=noninteractive
[ -r /etc/os-release ] || die "Système inconnu."
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = "ubuntu" ] || die "Ce script prévoit Ubuntu (système trouvé : ${ID:-?})."
CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
ARCH="$(dpkg --print-architecture)"
log "Système : Ubuntu ${VERSION_ID:-?} ($CODENAME, $ARCH)"

log "Mises à jour du système"
apt-get update -y
apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg ufw cryptsetup openssl restic \
  unattended-upgrades apt-listchanges jq e2fsprogs

log "Mises à jour de sécurité automatiques"
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
CONF
# Le serveur ne redémarre JAMAIS seul : le disque chiffré demande un adulte.
if [ ! -f /etc/apt/apt.conf.d/52secondbrain-pas-de-reboot ]; then
  cat >/etc/apt/apt.conf.d/52secondbrain-pas-de-reboot <<'CONF'
Unattended-Upgrade::Automatic-Reboot "false";
CONF
fi
systemctl enable --now unattended-upgrades >/dev/null 2>&1 || true

install -m 0755 -d /etc/apt/keyrings

log "Docker (dépôt officiel)"
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$ARCH signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $CODENAME stable" \
    >/etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
else
  log "  Docker déjà installé."
fi
# Après un redémarrage, Docker relance les conteneurs mais /srv/secondbrain reste
# vide et verrouillé (chattr +i, voir 02-volume-chiffre.sh) : ils échouent sans rien écrire.
systemctl enable --now docker
if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
  usermod -aG docker "$SUDO_USER"
  log "  $SUDO_USER ajouté au groupe docker (reconnectez-vous pour en profiter)."
fi

log "Tailscale (dépôt officiel)"
if ! command -v tailscale >/dev/null 2>&1; then
  curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/$CODENAME.noarmor.gpg" \
    -o /usr/share/keyrings/tailscale-archive-keyring.gpg
  curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/$CODENAME.tailscale-keyring.list" \
    -o /etc/apt/sources.list.d/tailscale.list
  apt-get update -y
  apt-get install -y tailscale
else
  log "  Tailscale déjà installé."
fi
systemctl enable --now tailscaled

if tailscale status >/dev/null 2>&1 && tailscale ip -4 >/dev/null 2>&1; then
  log "  Tailscale est déjà connecté : $(tailscale ip -4 | head -n1)"
else
  log "Connexion à Tailscale : ouvrez le lien affiché ci-dessous dans un navigateur."
  tailscale up --ssh --hostname="${TS_NAME:-serveur}"
fi

log "Pare-feu (ufw) : tout est refusé en entrée, sauf Tailscale"
ufw default deny incoming
ufw default allow outgoing
ufw allow in on tailscale0
if [ "$FERMER_SSH" -eq 1 ]; then
  ufw delete allow 22/tcp >/dev/null 2>&1 || true
  log "  SSH (port 22) fermé sur Internet. Utilisez : ssh ubuntu@<nom-tailscale>"
else
  ufw allow 22/tcp comment 'SSH temporaire - a fermer apres test Tailscale'
  log "  SSH (22) encore ouvert. Quand Tailscale SSH marche : sudo $0 --fermer-ssh"
fi
ufw --force enable

log "Terminé. Étape suivante : sudo ./02-volume-chiffre.sh /dev/disque"
