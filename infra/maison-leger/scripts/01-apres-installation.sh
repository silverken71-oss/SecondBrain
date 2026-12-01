#!/usr/bin/env bash
# Étape 1 (root) : sources Debian, pilote Wi-Fi Broadcom, NetworkManager,
# zram, sysctl, Docker (dépôt officiel), Tailscale, mises à jour automatiques.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

export DEBIAN_FRONTEND=noninteractive
# shellcheck source=/dev/null
. /etc/os-release
[ "${VERSION_CODENAME:-}" = "trixie" ] || warn "Ce script est prévu pour Debian 13 (trixie). Système détecté : ${VERSION_CODENAME:-inconnu}."
CODENAME="${VERSION_CODENAME:-trixie}"

msg "1/9 Dépôts Debian : contrib et non-free"
if [ -f /etc/apt/sources.list.d/debian.sources ]; then
  sed -i -E 's/^Components:.*/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources
fi
if [ -f /etc/apt/sources.list ] && grep -qE '^deb ' /etc/apt/sources.list; then
  sed -i -E '/^deb /{/contrib/!s/ main.*$/ main contrib non-free non-free-firmware/}' /etc/apt/sources.list
fi
apt-get update
ok "Sources à jour."

msg "2/9 Outils de base"
apt_installer ca-certificates curl gnupg openssl git sudo python3 restic \
  network-manager wpasupplicant wireless-tools rfkill zram-tools \
  unattended-upgrades apt-listchanges
ok "Outils installés."

msg "3/9 Pilote Wi-Fi Broadcom (BCM4360)"
apt_installer dkms linux-headers-amd64 broadcom-sta-dkms
cat > /etc/modprobe.d/secondbrain-broadcom.conf <<'CONF'
# Le pilote "wl" (broadcom-sta) remplace ces modules libres, qui ne gèrent pas la BCM4360.
blacklist b43
blacklist b43legacy
blacklist bcma
blacklist ssb
blacklist brcmsmac
blacklist brcmfmac
CONF
for m in b43 b43legacy brcmsmac brcmfmac bcma ssb; do
  modprobe -r "$m" 2>/dev/null || true
done
depmod -a
modprobe wl 2>/dev/null || warn "Le module wl ne charge pas encore : redémarrez l'iMac puis relancez ce script."
ok "Pilote prêt (chargé au prochain démarrage au plus tard)."

msg "4/9 NetworkManager"
if [ -f /etc/NetworkManager/NetworkManager.conf ]; then
  sed -i -E 's/^managed=false/managed=true/' /etc/NetworkManager/NetworkManager.conf
fi
systemctl enable NetworkManager
systemctl start NetworkManager || warn "NetworkManager ne démarre pas encore."
ok "NetworkManager actif. Le Wi-Fi se règle avec 02-wifi.sh."

msg "5/9 Mémoire : zram et swappiness"
cat > /etc/default/zramswap <<'CONF'
ALGO=zstd
PERCENT=50
PRIORITY=100
CONF
systemctl enable zramswap
systemctl restart zramswap || warn "zramswap ne démarre pas encore (redémarrage nécessaire ?)."
echo 'vm.swappiness=10' > /etc/sysctl.d/99-secondbrain.conf
sysctl -p /etc/sysctl.d/99-secondbrain.conf >/dev/null
ok "zram actif, vm.swappiness=10."

msg "6/9 Services inutiles : Bluetooth, avahi, cups"
for u in bluetooth avahi-daemon avahi-daemon.socket cups cups.socket cups-browsed; do
  if systemctl list-unit-files "$u.service" "$u" 2>/dev/null | grep -q "^$u"; then
    systemctl disable --now "$u" 2>/dev/null || true
    ok "$u désactivé."
  fi
done

msg "7/9 Docker (dépôt officiel, avec le plugin compose v2)"
install -m 0755 -d /etc/apt/keyrings
if [ ! -s /etc/apt/keyrings/docker.asc ]; then
  curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
fi
cat > /etc/apt/sources.list.d/docker.sources <<CONF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: ${CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
CONF
apt-get update
apt_installer docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
# Le premier utilisateur normal peut utiliser docker et sudo.
PREMIER="$(getent passwd 1000 | cut -d: -f1 || true)"
if [ -n "$PREMIER" ]; then
  usermod -aG docker,sudo "$PREMIER"
  ok "Utilisateur $PREMIER ajouté aux groupes docker et sudo."
fi
docker compose version

msg "8/9 Tailscale (dépôt officiel)"
if [ ! -s /usr/share/keyrings/tailscale-archive-keyring.gpg ]; then
  curl -fsSL "https://pkgs.tailscale.com/stable/debian/${CODENAME}.noarmor.gpg" -o /usr/share/keyrings/tailscale-archive-keyring.gpg
fi
curl -fsSL "https://pkgs.tailscale.com/stable/debian/${CODENAME}.tailscale-keyring.list" -o /etc/apt/sources.list.d/tailscale.list
apt-get update
apt_installer tailscale
systemctl enable --now tailscaled
ok "Tailscale installé. La connexion se fait dans 02-wifi.sh."

msg "9/9 Mises à jour de sécurité automatiques"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
CONF
cat > /etc/apt/apt.conf.d/52secondbrain-unattended <<'CONF'
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
CONF
systemctl enable --now unattended-upgrades

msg "Terminé. Étape suivante : ./02-wifi.sh"
