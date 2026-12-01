#!/usr/bin/env bash
# Étape 2 : chiffre le disque de données (LUKS2), le formate (ext4) et le monte
# dans /srv/secondbrain. La phrase secrète n'est JAMAIS enregistrée sur le serveur.
# Idempotent : si le disque est déjà chiffré, le script ne formate rien.
# Usage : sudo ./02-volume-chiffre.sh /dev/oracleoci/oraclevdb   (ou /dev/sdb)
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

DEVICE="${1:-}"
if [ -z "$DEVICE" ]; then
  echo "Usage : sudo $0 /dev/<disque>"
  echo "Disques visibles :"
  lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
  exit 1
fi
[ -b "$DEVICE" ] || die "$DEVICE n'est pas un disque."
DEVICE="$(readlink -f "$DEVICE")"

# Refuse le disque système et tout disque déjà monté
if lsblk -no MOUNTPOINTS "$DEVICE" | grep -q '[^[:space:]]'; then
  fstype_now="$(lsblk -no FSTYPE "$DEVICE" | head -n1)"
  if [ "$fstype_now" != "crypto_LUKS" ]; then
    die "$DEVICE (ou une partition) est déjà monté. Ce n'est sûrement pas le bon disque."
  fi
fi

mkdir -p "$CONF_DIR"
chmod 755 "$CONF_DIR"

# Protège le dossier vide : si le disque n'est pas monté, rien ne peut écrire
# dedans (Docker ne crée pas de données sur le disque non chiffré).
mkdir -p "$DATA_ROOT"
if ! is_unlocked; then
  chattr +i "$DATA_ROOT" 2>/dev/null || warn "chattr +i impossible sur $DATA_ROOT."
fi

if cryptsetup isLuks "$DEVICE" 2>/dev/null; then
  log "$DEVICE est déjà chiffré (LUKS). Aucun formatage."
else
  echo
  echo "!!! ATTENTION : tout le contenu de $DEVICE va être EFFACÉ. !!!"
  lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT "$DEVICE"
  echo
  echo "La phrase secrète protège vos documents. SANS ELLE, plus rien n'est lisible."
  echo "Choisissez une longue phrase (5 mots ou plus) et écrivez-la sur papier."
  printf 'Pour continuer, tapez EFFACER puis Entrée : '
  read -r reponse
  [ "$reponse" = "EFFACER" ] || die "Annulé (vous n'avez pas tapé EFFACER)."
  log "Chiffrement LUKS2 (saisissez la phrase secrète deux fois)"
  cryptsetup luksFormat --type luks2 --cipher aes-xts-plain64 --key-size 512 \
    --hash sha256 --pbkdf argon2id --label secondbrain-luks --verify-passphrase "$DEVICE"
fi

LUKS_UUID="$(cryptsetup luksUUID "$DEVICE")"
printf 'LUKS_UUID=%s\n' "$LUKS_UUID" >"$VOLUME_CONF"
chmod 644 "$VOLUME_CONF"
log "UUID du disque chiffré enregistré dans $VOLUME_CONF (aucun secret)."

if [ -e "/dev/mapper/$MAPPER_NAME" ]; then
  log "Disque déjà ouvert."
else
  log "Ouverture du disque (saisissez la phrase secrète)"
  cryptsetup open "$DEVICE" "$MAPPER_NAME"
fi

if ! blkid -o value -s TYPE "/dev/mapper/$MAPPER_NAME" >/dev/null 2>&1; then
  log "Création du système de fichiers ext4"
  mkfs.ext4 -L secondbrain-data "/dev/mapper/$MAPPER_NAME"
else
  log "Système de fichiers déjà présent : conservé."
fi

if is_unlocked; then
  log "Déjà monté sur $DATA_ROOT."
else
  mount -o noatime "/dev/mapper/$MAPPER_NAME" "$DATA_ROOT"
  log "Monté sur $DATA_ROOT."
fi
chmod 755 "$DATA_ROOT"
mkdir -p "$CONFIG_DIR"
chmod 700 "$CONFIG_DIR"

log "Terminé. Rien n'est écrit dans /etc/fstab ni /etc/crypttab : après un redémarrage,"
log "le disque reste fermé jusqu'à : sudo ./deverrouiller.sh"
log "Étape suivante : ./03-demarrer.sh"
