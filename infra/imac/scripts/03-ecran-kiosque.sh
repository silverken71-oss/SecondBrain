#!/usr/bin/env bash
# Étape 3 (root) : écran tableau de bord. X11 minimal + Chromium en mode kiosque,
# lancé automatiquement sur tty1 par l'utilisateur "ecran" (sans droits).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

UTIL=ecran
HOME_ECRAN="/home/${UTIL}"

msg "1/5 Paquets graphiques minimaux"
apt-get update
apt_installer xserver-xorg-core xserver-xorg-input-libinput xinit x11-xserver-utils \
  unclutter chromium fonts-dejavu-core fonts-noto-color-emoji
ok "X11 et Chromium installés."

msg "2/5 Utilisateur ${UTIL}"
if ! id "$UTIL" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "Ecran SecondBrain" "$UTIL"
fi
usermod -aG video,input "$UTIL"
ok "Utilisateur ${UTIL} prêt (sans mot de passe, sans sudo)."

msg "3/5 Jeton du kiosque"
install -d -m 700 -o "$UTIL" -g "$UTIL" "${HOME_ECRAN}/.config"
if [ ! -s "${HOME_ECRAN}/.config/secondbrain-token" ]; then
  secret 24 > "${HOME_ECRAN}/.config/secondbrain-token"
  ok "Jeton créé."
else
  ok "Jeton déjà présent."
fi
chown "${UTIL}:${UTIL}" "${HOME_ECRAN}/.config/secondbrain-token"
chmod 600 "${HOME_ECRAN}/.config/secondbrain-token"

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
# Lance l'écran tableau de bord sur la console 1 uniquement.
if [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
  exec startx -- -nolisten tcp vt1
fi
CONF
cat > "${HOME_ECRAN}/.xinitrc" <<'CONF'
#!/bin/sh
# Écran allumé si on touche : veille après 5 min, réveil à la souris ou au clavier.
xset s 300 300
xset +dpms
xset dpms 300 300 300
unclutter -idle 3 -root &

TOKEN="$(cat "$HOME/.config/secondbrain-token")"
URL="http://localhost:8080/#/aujourdhui?kiosk=1&token=${TOKEN}"

# Attend que le Hub réponde (démarrage lent du disque).
until curl -fs --max-time 3 http://localhost:8080/api/health >/dev/null 2>&1; do
  sleep 5
done

# Relance Chromium s'il se ferme ou plante.
while true; do
  chromium --kiosk --noerrdialogs --disable-translate --no-first-run \
    --disable-features=TranslateUI --process-per-site \
    --disk-cache-dir=/tmp/chromium-cache --disable-infobars \
    --password-store=basic --check-for-update-interval=31536000 \
    "$URL"
  sleep 3
done
CONF
chmod 755 "${HOME_ECRAN}/.xinitrc"
chown "${UTIL}:${UTIL}" "${HOME_ECRAN}/.bash_profile" "${HOME_ECRAN}/.xinitrc"
ok "Kiosque configuré."

msg "Terminé. Étape suivante : ./04-demarrer.sh"
echo "L'écran affichera le tableau de bord après le prochain redémarrage (ou : systemctl restart getty@tty1)."
