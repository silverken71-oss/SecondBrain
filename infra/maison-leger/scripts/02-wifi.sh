#!/usr/bin/env bash
# Étape 2 (root) : connecte l'iMac au Wi-Fi de la maison, puis à Tailscale.
# Le mot de passe est demandé ici, jamais écrit dans le dépôt.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

command -v nmcli >/dev/null || die "nmcli est absent. Lancez d'abord 01-apres-installation.sh."

msg "Recherche de la carte Wi-Fi"
nmcli radio wifi on
rfkill unblock wifi 2>/dev/null || true
IFACE="$(nmcli -t -f DEVICE,TYPE device | awk -F: '$2=="wifi"{print $1; exit}')"
if [ -z "$IFACE" ]; then
  die "Aucune carte Wi-Fi vue. Redémarrez, puis voir docs/09-IMAC-ETAPE-1.md (Problèmes fréquents)."
fi
ok "Carte Wi-Fi : $IFACE"

ACTUEL="$(nmcli -t -f ACTIVE,SSID device wifi 2>/dev/null | awk -F: '$1=="yes"{print $2; exit}')"
if [ -n "$ACTUEL" ]; then
  ok "Déjà connecté au Wi-Fi : $ACTUEL"
else
  msg "Réseaux Wi-Fi visibles"
  nmcli device wifi rescan ifname "$IFACE" 2>/dev/null || true
  sleep 3
  nmcli -f SSID,SIGNAL,SECURITY device wifi list ifname "$IFACE" || true
  read -r -p "Nom du Wi-Fi (SSID) : " SSID
  [ -n "$SSID" ] || die "Nom du Wi-Fi vide."
  read -r -s -p "Mot de passe du Wi-Fi : " MDP
  echo
  nmcli device wifi connect "$SSID" password "$MDP" ifname "$IFACE" \
    || die "Connexion impossible. Vérifiez le nom et le mot de passe."
  unset MDP
  # Connexion automatique à chaque démarrage, prioritaire sur le téléphone USB.
  nmcli connection modify "$SSID" connection.autoconnect yes connection.autoconnect-priority 100
  ok "Connecté à $SSID. Reconnexion automatique activée."
fi

msg "Test d'Internet par le Wi-Fi"
if curl -fsS --max-time 10 --interface "$IFACE" -o /dev/null https://deb.debian.org; then
  ok "Internet fonctionne par le Wi-Fi."
else
  warn "Pas d'Internet par le Wi-Fi. Vérifiez le Wi-Fi avant de débrancher le téléphone."
fi
ip -4 addr show "$IFACE" | grep inet || true

msg "Tailscale"
if tailscale status >/dev/null 2>&1; then
  ok "Tailscale est déjà connecté."
else
  echo "Un lien va s'afficher. Ouvrez-le sur un autre appareil et connectez-vous."
  tailscale up --hostname=secondbrain
fi
tailscale ip -4 || true

msg "Terminé. Vous pouvez débrancher le téléphone. Étape suivante : ./03-ecran-kiosque.sh"
