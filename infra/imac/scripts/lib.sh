#!/usr/bin/env bash
# Fonctions communes aux scripts SecondBrain iMac. À inclure avec "source".
# shellcheck shell=bash

DOSSIER_IMAC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export DOSSIER_IMAC

msg()  { printf '\n==> %s\n' "$*"; }
ok()   { printf '    [OK] %s\n' "$*"; }
warn() { printf '    [ATTENTION] %s\n' "$*" >&2; }
die()  { printf '    [ERREUR] %s\n' "$*" >&2; exit 1; }

exiger_root() {
  [ "$(id -u)" -eq 0 ] || die "Lancez ce script en root (commande : su -  puis relancez)."
}

# secret [octets] : chaîne hexadécimale aléatoire
secret() { openssl rand -hex "${1:-24}"; }

apt_installer() {
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$@"
}
