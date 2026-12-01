#!/usr/bin/env bash
# Fonctions communes du serveur en ligne (chargé par les autres scripts avec "source").
# shellcheck shell=bash disable=SC2034

# CLOUD_DIR peut être imposé (utilisé pour réutiliser les scripts ../../scripts/*-init.sh)
CLOUD_DIR="${CLOUD_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
INFRA_DIR="$CLOUD_DIR"
ENV_FILE="$CLOUD_DIR/.env"

# Emplacements sur le serveur
DATA_ROOT="${SB_DATA_ROOT_DEFAULT:-/srv/secondbrain}"   # point de montage du disque chiffré
MAPPER_NAME="secondbrain"                               # nom LUKS : /dev/mapper/secondbrain
CONF_DIR="/etc/secondbrain"                             # réglages NON secrets
VOLUME_CONF="$CONF_DIR/volume.conf"                     # contient LUKS_UUID
CONFIG_DIR="$DATA_ROOT/config"                          # secrets : sur le disque chiffré
REAL_ENV_FILE="$CONFIG_DIR/.env"
RESTIC_ENV_FILE="$CONFIG_DIR/restic.env"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
warn() { printf 'ATTENTION : %s\n' "$*" >&2; }
die() { printf 'ERREUR : %s\n' "$*" >&2; exit 1; }

need_root() {
  [ "$(id -u)" -eq 0 ] || die "Lancez ce script avec sudo : sudo $0 $*"
}

load_env() {
  [ -f "$ENV_FILE" ] || die "Fichier .env absent ou disque verrouillé. Lancez sudo ./deverrouiller.sh"
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
}

# Le disque chiffré est-il monté ?
is_unlocked() { mountpoint -q "$DATA_ROOT"; }

dc() { docker compose --project-directory "$CLOUD_DIR" -f "$CLOUD_DIR/docker-compose.yml" "$@"; }

occ() { dc exec -T -u www-data nextcloud php occ "$@"; }

# Secret aléatoire de 32 caractères (lettres et chiffres)
gen_secret() { openssl rand -base64 48 | tr -d '/+=\n' | cut -c1-32; }
