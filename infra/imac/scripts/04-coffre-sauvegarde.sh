#!/usr/bin/env bash
# Étape 4 (root) : coffre de sauvegarde. Serveur REST de restic en mode
# "ajout seul" (--append-only) : le serveur en ligne peut ajouter des
# sauvegardes, mais ne peut ni effacer ni modifier les anciennes.
# Écoute seulement sur l'adresse Tailscale, port 8000.
# Option : --regenerer pour créer un nouveau mot de passe d'accès.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

REST_VERSION="0.15.0"   # utilisée seulement si le paquet Debian est absent
COFFRE_USER=coffre
DATA=/srv/coffre
PORT=8000
UTIL_REST=serveur
HTPASSWD="${DATA}/.htpasswd"
REGENERER=0
[ "${1:-}" = "--regenerer" ] && REGENERER=1

msg "1/5 Adresse Tailscale"
command -v tailscale >/dev/null || die "Tailscale est absent. Lancez d'abord 01-apres-installation.sh."
TS_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
[ -n "$TS_IP" ] || die "Tailscale n'est pas connecté. Lancez : tailscale up --hostname=imac-ecran"
ok "Adresse Tailscale : ${TS_IP}"

msg "2/5 Programme rest-server"
apt-get update
apt_installer apache2-utils curl ca-certificates openssl
BIN=""
if apt-cache show restic-rest-server >/dev/null 2>&1 && apt_installer restic-rest-server; then
  BIN="$(command -v rest-server || true)"
  # Le service du paquet n'est pas utilisé : le nôtre est plus strict.
  systemctl disable --now restic-rest-server 2>/dev/null || true
  [ -n "$BIN" ] && ok "Paquet Debian restic-rest-server installé : ${BIN}"
fi
if [ -z "$BIN" ]; then
  warn "Pas de paquet Debian. Téléchargement de la version officielle ${REST_VERSION}."
  BIN=/usr/local/bin/rest-server
  if [ ! -x "$BIN" ] || ! "$BIN" --version 2>&1 | grep -q "$REST_VERSION"; then
    TMP="$(mktemp -d)"
    trap 'rm -rf "$TMP"' EXIT
    FICHIER="rest-server_${REST_VERSION}_linux_amd64.tar.gz"
    BASE="https://github.com/restic/rest-server/releases/download/v${REST_VERSION}"
    curl -fsSL -o "${TMP}/${FICHIER}" "${BASE}/${FICHIER}"
    curl -fsSL -o "${TMP}/SHA256SUMS" "${BASE}/SHA256SUMS"
    ATTENDU="$(awk -v f="$FICHIER" '$2==f{print $1}' "${TMP}/SHA256SUMS")"
    [ -n "$ATTENDU" ] || die "Empreinte introuvable pour ${FICHIER}."
    REEL="$(sha256sum "${TMP}/${FICHIER}" | cut -d' ' -f1)"
    [ "$ATTENDU" = "$REEL" ] || die "Empreinte SHA256 différente : téléchargement refusé."
    tar -xzf "${TMP}/${FICHIER}" -C "$TMP"
    TROUVE="$(find "$TMP" -type f -name rest-server | head -n 1)"
    [ -n "$TROUVE" ] || die "rest-server absent de l'archive."
    install -m 0755 "$TROUVE" "$BIN"
  fi
  ok "rest-server ${REST_VERSION} prêt (SHA256 vérifié)."
fi

msg "3/5 Utilisateur ${COFFRE_USER} et dossier ${DATA}"
if ! id "$COFFRE_USER" >/dev/null 2>&1; then
  adduser --system --group --no-create-home --home "$DATA" "$COFFRE_USER"
fi
install -d -m 700 -o "$COFFRE_USER" -g "$COFFRE_USER" "$DATA"
ok "Dossier ${DATA} sur le disque interne."

msg "4/5 Accès du serveur en ligne (utilisateur ${UTIL_REST})"
if [ -s "$HTPASSWD" ] && grep -q "^${UTIL_REST}:" "$HTPASSWD" && [ "$REGENERER" -eq 0 ]; then
  ok "Accès déjà créé. Pour un nouveau mot de passe : ./04-coffre-sauvegarde.sh --regenerer"
  MDP=""
else
  MDP="$(secret 24)"
  if [ -s "$HTPASSWD" ]; then
    printf '%s' "$MDP" | htpasswd -iB "$HTPASSWD" "$UTIL_REST"
  else
    printf '%s' "$MDP" | htpasswd -iBc "$HTPASSWD" "$UTIL_REST"
  fi
fi
chown "$COFFRE_USER":"$COFFRE_USER" "$HTPASSWD"
chmod 600 "$HTPASSWD"

msg "5/5 Service systemd coffre-restic"
cat > /etc/systemd/system/coffre-restic.service <<CONF
[Unit]
Description=Coffre de sauvegarde SecondBrain (restic REST server, ajout seul)
After=network-online.target tailscaled.service
Wants=network-online.target

[Service]
User=${COFFRE_USER}
Group=${COFFRE_USER}
ExecStart=${BIN} --path ${DATA} --listen ${TS_IP}:${PORT} --append-only --private-repos
Restart=always
RestartSec=10
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=${DATA}

[Install]
WantedBy=multi-user.target
CONF
systemctl daemon-reload
systemctl enable coffre-restic
systemctl restart coffre-restic
sleep 2
systemctl is-active --quiet coffre-restic || die "Le service ne démarre pas : journalctl -u coffre-restic"
ok "Service actif sur ${TS_IP}:${PORT} (ajout seul, dépôts privés)."

if [ -n "$MDP" ]; then
  echo
  echo "=============================================================="
  echo " MOT DE PASSE DU COFFRE (affiché une seule fois). Copiez-le :"
  echo "   utilisateur : ${UTIL_REST}"
  echo "   mot de passe : ${MDP}"
  echo " Adresse de dépôt pour le serveur en ligne :"
  echo "   rest:http://${UTIL_REST}:<mot de passe>@${TS_IP}:${PORT}/${UTIL_REST}"
  echo "=============================================================="
fi
unset MDP
df -h "$DATA" | tail -n 1
msg "Terminé. Étape suivante : ./03-ecran-kiosque.sh (après l'étape serveur en ligne)."
