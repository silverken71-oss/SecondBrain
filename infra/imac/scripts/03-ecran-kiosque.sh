#!/usr/bin/env bash
# Étape 3 (root) : écran familial. X11 minimal + Chromium en mode kiosque,
# lancé sur tty1 par l'utilisateur "ecran" (sans droits). Il affiche le Hub
# hébergé sur le serveur en ligne. À lancer après l'étape serveur en ligne
# (docs/10-SERVEUR-EN-LIGNE.md) : il faut l'adresse du serveur et le jeton.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

UTIL=ecran
HOME_ECRAN="/home/${UTIL}"
CONF_DIR=/etc/secondbrain
CONF="${CONF_DIR}/ecran.conf"

msg "1/5 Paquets graphiques minimaux"
apt-get update
apt_installer xserver-xorg-core xserver-xorg-input-libinput xinit x11-xserver-utils \
  unclutter chromium curl fonts-dejavu-core fonts-noto-color-emoji
ok "X11 et Chromium installés."

msg "2/5 Utilisateur ${UTIL}"
if ! id "$UTIL" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "Ecran SecondBrain" "$UTIL"
fi
usermod -aG video,input "$UTIL"
ok "Utilisateur ${UTIL} prêt (sans mot de passe, sans sudo)."

msg "3/5 Adresse du serveur et jeton"
ANCIEN_URL=""; ANCIEN_TOKEN=""
if [ -f "$CONF" ]; then
  ANCIEN_URL="$(sed -n "s/^SB_SERVEUR_URL='\(.*\)'$/\1/p" "$CONF" | head -n 1)"
  ANCIEN_TOKEN="$(sed -n "s/^TOKEN='\(.*\)'$/\1/p" "$CONF" | head -n 1)"
  ok "Réglage déjà présent : ${ANCIEN_URL}. Entrée vide = le garder."
fi
echo "Exemple d'adresse : https://secondbrain.nom-du-reseau.ts.net"
read -r -p "Adresse du serveur : " SB_SERVEUR_URL
SB_SERVEUR_URL="${SB_SERVEUR_URL:-$ANCIEN_URL}"
SB_SERVEUR_URL="${SB_SERVEUR_URL%/}"
case "$SB_SERVEUR_URL" in
  https://*) ;;
  *) die "L'adresse doit commencer par https://" ;;
esac
[[ "$SB_SERVEUR_URL" =~ ^https://[A-Za-z0-9._:-]+$ ]] || die "Adresse invalide (lettres, chiffres, points et tirets seulement)."
read -r -s -p "Jeton du kiosque (donné par le serveur) : " TOKEN
echo
TOKEN="${TOKEN:-$ANCIEN_TOKEN}"
[ -n "$TOKEN" ] || die "Jeton vide."
[[ "$TOKEN" =~ ^[A-Za-z0-9._~-]+$ ]] || die "Jeton invalide (lettres, chiffres, . _ ~ - seulement)."

install -d -m 755 "$CONF_DIR"
umask 077
cat > "$CONF" <<CONF
SB_SERVEUR_URL='${SB_SERVEUR_URL}'
TOKEN='${TOKEN}'
CONF
chown root:"$UTIL" "$CONF"
chmod 640 "$CONF"
umask 022
unset TOKEN
ok "Réglage écrit dans ${CONF} (root:${UTIL}, 640)."

msg "4/5 Connexion automatique sur tty1"
install -d /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<CONF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin ${UTIL} --noclear %I \$TERM
CONF
systemctl daemon-reload

msg "5/5 Démarrage du kiosque (startx, xinitrc)"
cat > "${HOME_ECRAN}/.bash_profile" <<'CONF'
# Lance l'écran familial sur la console 1 uniquement.
if [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
  exec startx -- -nolisten tcp vt1
fi
CONF
cat > "${HOME_ECRAN}/.xinitrc" <<'CONF'
#!/bin/sh
# Veille après 5 min sans activité. Réveil à la souris ou au clavier.
xset s 300 300
xset +dpms
xset dpms 300 300 300
unclutter -idle 3 -root &

# shellcheck disable=SC1091
. /etc/secondbrain/ecran.conf
URL="${SB_SERVEUR_URL}/#/aujourdhui?kiosk=1&token=${TOKEN}"

# Attend le serveur au plus 2 minutes (Wi-Fi et Tailscale démarrent lentement).
# Si le serveur reste muet, Chromium s'ouvre quand même : l'application (PWA)
# affiche alors les dernières données gardées en mémoire.
i=0
until curl -fs --max-time 5 "${SB_SERVEUR_URL}/api/health" >/dev/null 2>&1; do
  i=$((i + 1))
  [ "$i" -ge 24 ] && break
  sleep 5
done

# Relance Chromium s'il se ferme ou plante.
while true; do
  chromium --kiosk --noerrdialogs --disable-translate --no-first-run \
    --disable-features=TranslateUI --disable-infobars \
    --password-store=basic --check-for-update-interval=31536000 \
    "$URL"
  sleep 5
done
CONF
chmod 755 "${HOME_ECRAN}/.xinitrc"
chown "${UTIL}:${UTIL}" "${HOME_ECRAN}/.bash_profile" "${HOME_ECRAN}/.xinitrc"
ok "Kiosque configuré."

msg "Terminé."
echo "L'écran affichera le Hub après le prochain redémarrage (ou : systemctl restart getty@tty1)."
