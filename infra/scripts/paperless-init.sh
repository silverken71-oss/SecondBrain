#!/usr/bin/env bash
# Crée étiquettes, types de documents et comptes mail (modèles) dans Paperless via l'API REST.
# Idempotent : ne recrée pas ce qui existe. Les mots de passe mail restent à saisir
# à la main dans Paperless (action humaine).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_env

BASE="http://localhost:8000/api"
AUTH="${PL_ADMIN_USER:-admin}:${PL_ADMIN_PASSWORD:?}"

api() { # api METHODE CHEMIN [JSON]
  local method="$1" path="$2" data="${3:-}"
  if [ -n "$data" ]; then
    printf '%s' "$data" | dc exec -T paperless curl -sS -u "$AUTH" -X "$method" \
      -H 'Content-Type: application/json' --data-binary @- "$BASE/$path"
  else
    dc exec -T paperless curl -sS -u "$AUTH" -X "$method" "$BASE/$path"
  fi
}

exists() { # exists ENDPOINT NOM
  api GET "$1/?page_size=1000" | grep -q "\"name\":\"$2\""
}

log "Attente de Paperless..."
for _ in $(seq 1 60); do
  if dc exec -T paperless curl -fsS -o /dev/null -u "$AUTH" "$BASE/" 2>/dev/null; then break; fi
  sleep 5
done

create() { # create ENDPOINT NOM [JSON_EXTRA]
  local ep="$1" name="$2" extra="${3:-}"
  if exists "$ep" "$name"; then
    log "  $ep : $name existe"
  else
    api POST "$ep/" "{\"name\":\"$name\",\"matching_algorithm\":6$extra}" >/dev/null
    log "  $ep : $name créé"
  fi
}

log "Étiquettes"
for t in "Identité" "Famille" "Maison" "Santé" "Finances" "Impôts" "Véhicules" "Travail" "Voyages" "Assurances"; do
  create tags "$t"
done
create tags "sensible" ',"color":"#d32f2f","is_inbox_tag":false'

log "Types de document"
for d in "Facture" "Contrat" "Attestation" "Courrier" "Avis d'imposition" "Ordonnance" \
         "Bulletin de paie" "Relevé bancaire" "Pièce d'identité" "Devis"; do
  create document_types "$d"
done

log "Comptes mail (modèles : à compléter dans Paperless > Courrier)"
mail_account() { # NOM SERVEUR UTILISATEUR
  if exists mail_accounts "$1"; then
    log "  compte $1 existe"
  else
    api POST mail_accounts/ "{\"name\":\"$1\",\"imap_server\":\"$2\",\"imap_port\":993,\"imap_security\":2,\"username\":\"$3\",\"password\":\"CHANGE_ME\",\"character_set\":\"UTF-8\"}" >/dev/null
    log "  compte $1 créé (mot de passe à saisir)"
  fi
}
mail_account "univ-reims" "CHANGE_ME_SERVEUR_IMAP_UNIV" "prenom.nom@univ-reims.fr"
mail_account "gmail" "imap.gmail.com" "CHANGE_ME@gmail.com"
mail_account "hotmail" "outlook.office365.com" "CHANGE_ME@hotmail.fr"

log "Terminé. Créez maintenant un jeton API (Mon profil) et mettez-le dans SB_PAPERLESS_TOKEN (.env)."
