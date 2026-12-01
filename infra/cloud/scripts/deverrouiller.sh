#!/usr/bin/env bash
# À lancer après chaque redémarrage du serveur, par un adulte, en SSH Tailscale.
# Ouvre le disque chiffré (phrase secrète), le monte et démarre tous les services.
# Usage : sudo ./deverrouiller.sh
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

[ -f "$VOLUME_CONF" ] || die "Disque jamais préparé (lancez d'abord 02-volume-chiffre.sh)."
# shellcheck disable=SC1090
. "$VOLUME_CONF"
: "${LUKS_UUID:?LUKS_UUID manquant dans $VOLUME_CONF}"
DEVICE="/dev/disk/by-uuid/$LUKS_UUID"
# Installation sans terminal : le coffre est un fichier (LUKS_FILE) et non un disque.
[ -z "${LUKS_FILE:-}" ] || DEVICE="$LUKS_FILE"
[ -e "$DEVICE" ] || die "Disque chiffré introuvable ($LUKS_UUID). Le volume est-il attaché dans Oracle ?"

if [ -e "/dev/mapper/$MAPPER_NAME" ]; then
  log "Disque déjà ouvert."
else
  log "Saisissez la phrase secrète du disque."
  cryptsetup open "$DEVICE" "$MAPPER_NAME"
fi

if is_unlocked; then
  log "Déjà monté sur $DATA_ROOT."
else
  mount -o noatime "/dev/mapper/$MAPPER_NAME" "$DATA_ROOT"
  log "Monté sur $DATA_ROOT."
fi

[ -f "$REAL_ENV_FILE" ] || die "$REAL_ENV_FILE absent : lancez 03-demarrer.sh une première fois."
# Le lien .env pointe vers le disque chiffré
ln -sfn "$REAL_ENV_FILE" "$ENV_FILE"

log "Démarrage des services"
systemctl start docker
dc up -d

log "Attente des services (jusqu'à 5 minutes)..."
for _ in $(seq 1 60); do
  if [ -z "$(dc ps --format '{{.Name}} {{.Health}}' | grep -E 'starting|unhealthy' || true)" ] \
     && [ -n "$(dc ps -q)" ]; then
    break
  fi
  sleep 5
done
dc ps
log "Terminé. L'écran de l'iMac se reconnecte tout seul."
