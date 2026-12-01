#!/usr/bin/env bash
# Fonctions communes aux scripts SecondBrain iMac. À inclure avec "source".
# shellcheck shell=bash

DOSSIER_IMAC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export DOSSIER_IMAC
ENV_FILE="${DOSSIER_IMAC}/.env"

msg()  { printf '\n==> %s\n' "$*"; }
ok()   { printf '    [OK] %s\n' "$*"; }
warn() { printf '    [ATTENTION] %s\n' "$*" >&2; }
die()  { printf '    [ERREUR] %s\n' "$*" >&2; exit 1; }

exiger_root() {
  [ "$(id -u)" -eq 0 ] || die "Lancez ce script en root (commande : su -  puis relancez)."
}

# env_get CLE : valeur de CLE dans .env (vide si absente)
env_get() {
  [ -f "$ENV_FILE" ] || return 0
  { grep -E "^${1}=" "$ENV_FILE" || true; } | tail -n 1 | cut -d= -f2-
}

# env_set CLE VALEUR : crée ou remplace la ligne CLE=VALEUR dans .env
env_set() {
  local cle="$1" valeur="$2" tmp
  tmp="$(mktemp)"
  if grep -qE "^${cle}=" "$ENV_FILE"; then
    CLE="$cle" VAL="$valeur" awk 'BEGIN{FS=OFS="="} $1==ENVIRON["CLE"]{print ENVIRON["CLE"]"="ENVIRON["VAL"]; next} {print}' "$ENV_FILE" > "$tmp"
  else
    cat "$ENV_FILE" > "$tmp"
    printf '%s=%s\n' "$cle" "$valeur" >> "$tmp"
  fi
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
}

# secret [octets] : chaîne hexadécimale aléatoire
secret() { openssl rand -hex "${1:-24}"; }

apt_installer() {
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$@"
}
