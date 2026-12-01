#!/usr/bin/env bash
# Préparation : vérifie Docker, crée les dossiers, génère les secrets dans .env.
# Peut être relancé sans risque (ne remplace jamais un .env existant).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

command -v docker >/dev/null 2>&1 || die "Docker n'est pas installé (https://docs.docker.com/engine/install/)."
docker compose version >/dev/null 2>&1 || die "Le plugin « docker compose » est absent."
command -v openssl >/dev/null 2>&1 || die "openssl est absent (sudo apt install openssl)."
docker info >/dev/null 2>&1 || log "Attention : le service Docker ne répond pas (droits ou service arrêté)."

gen_secret() { openssl rand -base64 33 | tr -d '/+=\n' | cut -c1-32; }

if [ -f "$ENV_FILE" ]; then
  log ".env existe déjà : conservé tel quel."
else
  [ -f "$INFRA_DIR/.env.example" ] || die ".env.example introuvable."
  tmp="$(mktemp)"
  while IFS= read -r line || [ -n "$line" ]; do
    # Chaque CHANGE_ME reçoit son propre secret aléatoire
    while [[ "$line" == *CHANGE_ME* ]]; do
      line="${line/CHANGE_ME/$(gen_secret)}"
    done
    printf '%s\n' "$line" >>"$tmp"
  done <"$INFRA_DIR/.env.example"
  mv "$tmp" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  log ".env créé avec des secrets aléatoires (droits 600)."
fi
chmod 600 "$ENV_FILE"

load_env
root="${SB_DATA_ROOT:?SB_DATA_ROOT manquant dans .env}"
log "Création des dossiers dans $root"
mkdir -p "$root"/{postgres-nc,postgres-pl,hub,ntfy,backup-dumps} \
         "$root"/nextcloud/{html,data} \
         "$root"/paperless/{data,media,export} \
         "${SB_CONSUME_DIR:?SB_CONSUME_DIR manquant}"
# 33 = www-data (Nextcloud) ; Paperless tourne avec le même identifiant
chown -R 33:33 "$root/nextcloud" "$root/paperless" 2>/dev/null \
  || log "Astuce : relancez avec sudo pour régler les droits (chown 33:33)."
chmod 700 "$root/backup-dumps"

log "Vérification de la configuration compose"
dc config -q && log "Configuration valide."

cat <<MSG

Suite :
  1. Vérifiez TS_HOST et SB_BIND_IP dans $ENV_FILE
  2. cd $INFRA_DIR && docker compose up -d        (ajoutez --profile ia pour Ollama)
  3. scripts/nextcloud-init.sh   puis   scripts/paperless-init.sh
  4. Notez RESTIC_PASSWORD hors du PC (coffre de mots de passe, papier).
MSG
