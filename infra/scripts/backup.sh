#!/usr/bin/env bash
# Sauvegarde chiffrée (restic) : données + dumps PostgreSQL -> disque externe.
# Rétention : 7 jours, 4 semaines, 12 mois. Puis nettoyage et vérification.
# À lancer chaque nuit : voir docs/04-INSTALLATION.md (cron).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_env

repo="${SB_BACKUP_REPO:?SB_BACKUP_REPO manquant}"
root="${SB_DATA_ROOT:?}"
export RESTIC_PASSWORD="${RESTIC_PASSWORD:?RESTIC_PASSWORD manquant}"
export RESTIC_REPOSITORY="$repo"

parent="$(dirname "$repo")"
[ -d "$parent" ] || die "Disque de sauvegarde absent : $parent (branchez et montez le disque)."

if command -v restic >/dev/null 2>&1; then
  rt() { restic "$@"; }
else
  log "restic absent : utilisation de l'image Docker."
  rt() {
    docker run --rm -e RESTIC_PASSWORD -e RESTIC_REPOSITORY=/repo \
      -v "$repo:/repo" -v "$root:$root:ro" -v "$INFRA_DIR:$INFRA_DIR:ro" \
      restic/restic:0.17.3 "$@"
  }
fi

if ! rt cat config >/dev/null 2>&1; then
  log "Initialisation du dépôt restic"
  mkdir -p "$repo"
  rt init
fi

dumps="$root/backup-dumps"
mkdir -p "$dumps"
chmod 700 "$dumps"

maintenance_off() { occ maintenance:mode --off >/dev/null 2>&1 || true; }
trap maintenance_off EXIT

log "Nextcloud en mode maintenance (courte durée)"
occ maintenance:mode --on >/dev/null

log "Dumps PostgreSQL"
dc exec -T nc-db pg_dump -U nextcloud -d nextcloud | gzip >"$dumps/nextcloud.sql.gz.tmp"
mv "$dumps/nextcloud.sql.gz.tmp" "$dumps/nextcloud.sql.gz"
dc exec -T pl-db pg_dump -U paperless -d paperless | gzip >"$dumps/paperless.sql.gz.tmp"
mv "$dumps/paperless.sql.gz.tmp" "$dumps/paperless.sql.gz"

log "Sauvegarde restic"
# Les dossiers postgres bruts sont exclus : les dumps suffisent et sont cohérents.
rt backup "$root" "$INFRA_DIR/.env" "$INFRA_DIR/docker-compose.yml" "$INFRA_DIR/Caddyfile" \
  --exclude "$root/postgres-nc" --exclude "$root/postgres-pl" \
  --exclude "$root/nextcloud/html/data" --tag secondbrain

maintenance_off
trap - EXIT

log "Rétention et nettoyage"
rt forget --tag secondbrain --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune

log "Vérification du dépôt"
rt check

log "Sauvegarde terminée."
