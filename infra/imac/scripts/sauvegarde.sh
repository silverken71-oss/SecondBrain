#!/usr/bin/env bash
# Sauvegarde chiffrée avec restic.
#   ./sauvegarde.sh              sauvegarde maintenant
#   ./sauvegarde.sh --installer  installe la sauvegarde quotidienne (03h30, systemd)
# Dépôt : SB_BACKUP_REPO dans .env (disque interne, ou clé USB montée).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

MDP_RESTIC=/etc/secondbrain/restic-password

if [ "${1:-}" = "--installer" ]; then
  msg "Installation de la sauvegarde quotidienne"
  cat > /etc/systemd/system/secondbrain-sauvegarde.service <<CONF
[Unit]
Description=Sauvegarde SecondBrain (restic)

[Service]
Type=oneshot
ExecStart=${DOSSIER_IMAC}/scripts/sauvegarde.sh
Nice=10
IOSchedulingClass=idle
CONF
  cat > /etc/systemd/system/secondbrain-sauvegarde.timer <<'CONF'
[Unit]
Description=Sauvegarde SecondBrain chaque nuit

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true
RandomizedDelaySec=10min

[Install]
WantedBy=timers.target
CONF
  systemctl daemon-reload
  systemctl enable --now secondbrain-sauvegarde.timer
  ok "Sauvegarde programmée chaque nuit à 03h30."
  systemctl list-timers secondbrain-sauvegarde.timer --no-pager || true
  exit 0
fi

[ -f "$ENV_FILE" ] || die ".env introuvable. Lancez d'abord 04-demarrer.sh."
DATA_ROOT="$(env_get SB_DATA_ROOT)"; DATA_ROOT="${DATA_ROOT:-/srv/secondbrain}"
REPO="$(env_get SB_BACKUP_REPO)"; REPO="${REPO:-/srv/sauvegardes/secondbrain}"
MONTAGE="$(env_get SB_BACKUP_MONTAGE)"

if [ -n "$MONTAGE" ] && ! mountpoint -q "$MONTAGE"; then
  die "Le disque de sauvegarde n'est pas monté sur ${MONTAGE}. Branchez-le."
fi

msg "Mot de passe de chiffrement restic"
if [ ! -s "$MDP_RESTIC" ]; then
  install -d -m 700 "$(dirname "$MDP_RESTIC")"
  secret 24 > "$MDP_RESTIC"
  chmod 600 "$MDP_RESTIC"
  warn "Mot de passe créé dans ${MDP_RESTIC}. COPIEZ-LE hors de l'iMac (sans lui, la sauvegarde est perdue)."
fi
export RESTIC_PASSWORD_FILE="$MDP_RESTIC"
export RESTIC_REPOSITORY="$REPO"

if ! restic cat config >/dev/null 2>&1; then
  mkdir -p "$REPO"
  restic init
  ok "Dépôt restic créé : ${REPO}"
fi

msg "Export Paperless (copie cohérente de la base)"
if docker compose --env-file "$ENV_FILE" -f "${DOSSIER_IMAC}/docker-compose.yml" exec -T paperless document_exporter ../export -f -z >/dev/null 2>&1; then
  ok "Export Paperless fait."
else
  warn "Export Paperless impossible (Paperless arrêté ?). La base SQLite est copiée telle quelle."
fi

msg "Sauvegarde"
restic backup --tag secondbrain \
  --exclude "${DATA_ROOT}/paperless/data/log" \
  --exclude "${DATA_ROOT}/paperless/media/documents/thumbnails" \
  "$DATA_ROOT" "${DOSSIER_IMAC}/.env" "${DOSSIER_IMAC}/radicale/users" "${DOSSIER_IMAC}/radicale/rights"

msg "Nettoyage des anciennes sauvegardes"
restic forget --prune --keep-daily 7 --keep-weekly 4 --keep-monthly 6
restic check --read-data-subset=2% || warn "Vérification restic : problème signalé."
ok "Sauvegarde terminée."
