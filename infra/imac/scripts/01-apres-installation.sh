#!/usr/bin/env bash
# Étape 1 (root) : sources Debian, pilote Wi-Fi Broadcom, NetworkManager,
# zram, Tailscale (dépôt officiel), mises à jour automatiques.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

export DEBIAN_FRONTEND=noninteractive
# shellcheck source=/dev/null
. /etc/os-release
[ "${VERSION_CODENAME:-}" = "trixie" ] || warn "Ce script est prévu pour Debian 13 (trixie). Système détecté : ${VERSION_CODENAME:-inconnu}."
CODENAME="${VERSION_CODENAME:-trixie}"

msg "1/7 Dépôts Debian : contrib et non-free"
if [ -f /etc/apt/sources.list.d/debian.sources ]; then
  sed -i -E 's/^Components:.*/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources
fi
if [ -f /etc/apt/sources.list ] && grep -qE '^deb ' /etc/apt/sources.list; then
  sed -i -E '/^deb /{/contrib/!s/ main.*$/ main contrib non-free non-free-firmware/}' /etc/apt/sources.list
fi
apt-get update
ok "Sources à jour."

msg "2/7 Outils de base"
apt_installer ca-certificates curl gnupg openssl sudo restic apache2-utils \
  network-manager wpasupplicant wireless-tools rfkill zram-tools \
  unattended-upgrades apt-listchanges
ok "Outils installés."

msg "3/7 Pilote Wi-Fi Broadcom (BCM4360)"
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

msg "4/7 NetworkManager"
if [ -f /etc/NetworkManager/NetworkManager.conf ]; then
  sed -i -E 's/^managed=false/managed=true/' /etc/NetworkManager/NetworkManager.conf
fi
systemctl enable NetworkManager
systemctl start NetworkManager || warn "NetworkManager ne démarre pas encore."
ok "NetworkManager actif. Le Wi-Fi se règle avec 02-wifi.sh."

msg "5/7 Mémoire : zram et swappiness"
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

msg "6/7 Tailscale (dépôt officiel)"
if [ ! -s /usr/share/keyrings/tailscale-archive-keyring.gpg ]; then
  curl -fsSL "https://pkgs.tailscale.com/stable/debian/${CODENAME}.noarmor.gpg" -o /usr/share/keyrings/tailscale-archive-keyring.gpg
fi
curl -fsSL "https://pkgs.tailscale.com/stable/debian/${CODENAME}.tailscale-keyring.list" -o /etc/apt/sources.list.d/tailscale.list
apt-get update
apt_installer tailscale
systemctl enable --now tailscaled
if tailscale status >/dev/null 2>&1; then
  ok "Tailscale est déjà connecté."
else
  echo "Un lien va s'afficher. Ouvrez-le sur un autre appareil et connectez-vous."
  tailscale up --hostname=imac-ecran
fi
tailscale ip -4 || true

msg "7/7 Mises à jour de sécurité automatiques"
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

msg "Terminé. Redémarrez (reboot), puis lancez ./02-wifi.sh"
