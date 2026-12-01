#!/usr/bin/env bash
# Configure Nextcloud : groupes, comptes, applis, calendriers/listes partagés.
# Idempotent : on peut le relancer. Nextcloud doit être démarré et en bonne santé.
#
# Chiffrement côté serveur : DÉSACTIVÉ par défaut (choix volontaire). Il complique
# la restauration et protège peu si le disque est déjà chiffré (LUKS, voir
# docs/06-SECURITE.md). Pour l'activer : occ app:enable encryption &&
# occ encryption:enable  (à décider AVANT d'ajouter des fichiers).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_env

log "Attente de Nextcloud..."
for _ in $(seq 1 60); do
  if occ status 2>/dev/null | grep -q 'installed: true'; then break; fi
  sleep 5
done
occ status 2>/dev/null | grep -q 'installed: true' || die "Nextcloud n'est pas prêt."

log "Réglages généraux"
occ config:system:set default_phone_region --value=FR >/dev/null
occ config:system:set default_language --value=fr >/dev/null
occ config:system:set default_locale --value=fr_FR >/dev/null
occ config:system:set maintenance_window_start --type=integer --value=3 >/dev/null
# Paperless range les fichiers hors de Nextcloud : on relit le disque
occ config:system:set filesystem_check_changes --type=integer --value=1 >/dev/null
occ background:cron >/dev/null

log "Groupes"
for g in famille adultes enfants; do
  if occ group:list --output=plain 2>/dev/null | grep -q "^- $g:"; then
    log "  groupe $g : existe"
  else
    occ group:add "$g" >/dev/null
    log "  groupe $g : créé"
  fi
done

log "Applications"
for app in calendar tasks contacts deck notes twofactor_totp; do
  if occ app:list --output=plain 2>/dev/null | sed -n '/^Disabled/q;p' | grep -q "^  - $app:"; then
    log "  $app : déjà active"
  else
    occ app:install "$app" >/dev/null 2>&1 || occ app:enable "$app" >/dev/null
    log "  $app : active"
  fi
done

log "Comptes (NC_USERS = nom:groupe:motdepasse,...)"
owner=""; owner_pw=""
IFS=',' read -r -a users <<<"${NC_USERS:-}"
for entry in "${users[@]}"; do
  [ -n "$entry" ] || continue
  IFS=':' read -r name grp pw <<<"$entry"
  [ -n "$name" ] && [ -n "$grp" ] && [ -n "$pw" ] || die "NC_USERS mal formé : $entry"
  if occ user:info "$name" >/dev/null 2>&1; then
    log "  $name : existe"
  else
    dc exec -T -u www-data -e OC_PASS="$pw" nextcloud \
      php occ user:add --password-from-env --display-name="$name" --group="$grp" "$name" >/dev/null
    log "  $name : créé ($grp)"
  fi
  occ group:adduser famille "$name" >/dev/null 2>&1 || true
  if [ -z "$owner" ] && [ "$grp" = "adultes" ]; then owner="$name"; owner_pw="$pw"; fi
done
[ -n "$owner" ] || die "Il faut au moins un compte du groupe adultes."

log "Dossier « À classer » pour Paperless"
occ files:scan --quiet "$(basename "$(dirname "$(dirname "$SB_CONSUME_DIR")")")" >/dev/null 2>&1 || true

log "Calendriers-listes partagés avec le groupe famille (propriétaire : $owner)"
declare -A uri=( ["Tâches"]="T%C3%A2ches" ["Courses"]="Courses" ["Rappels"]="Rappels" )
for name in "Tâches" "Courses" "Rappels"; do
  u="${uri[$name]}"
  code="$(dc exec -T nextcloud curl -s -o /dev/null -w '%{http_code}' -u "$owner:$owner_pw" \
    -X PROPFIND -H 'Depth: 0' "http://localhost/remote.php/dav/calendars/$owner/$u/" || true)"
  if [ "$code" != "207" ]; then
    occ dav:create-calendar "$owner" "$name" >/dev/null 2>&1 || true
    log "  $name : créé"
  else
    log "  $name : existe"
  fi
  body='<?xml version="1.0" encoding="utf-8"?><CS:share xmlns:D="DAV:" xmlns:CS="http://calendarserver.org/ns/"><CS:set><D:href>principal:principals/groups/famille</D:href><CS:read-write/></CS:set></CS:share>'
  dc exec -T nextcloud curl -s -o /dev/null -u "$owner:$owner_pw" -X POST \
    -H 'Content-Type: application/xml; charset=utf-8' --data "$body" \
    "http://localhost/remote.php/dav/calendars/$owner/$u/" || true
  log "  $name : partagé (lecture/écriture) avec famille"
done

log "Terminé. Activez la double authentification (2FA) pour chaque adulte."
log "Rappel : les enfants sont limités côté Hub ; réglez leurs partages en lecture seule dans Nextcloud si besoin."
