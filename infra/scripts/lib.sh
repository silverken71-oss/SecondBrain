#!/usr/bin/env bash
# Fonctions communes (chargé par les autres scripts avec "source").
# shellcheck shell=bash
INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$INFRA_DIR/.env"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf 'ERREUR : %s\n' "$*" >&2; exit 1; }

load_env() {
  [ -f "$ENV_FILE" ] || die "Fichier .env absent. Lancez d'abord scripts/setup.sh"
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
}

dc() { docker compose --project-directory "$INFRA_DIR" -f "$INFRA_DIR/docker-compose.yml" "$@"; }

occ() { dc exec -T -u www-data nextcloud php occ "$@"; }
