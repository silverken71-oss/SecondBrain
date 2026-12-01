#!/usr/bin/env bash
# Étape 4 (root) : crée .env et les secrets, les comptes Radicale, démarre tout.
# Peut être relancé sans risque : ce qui existe déjà n'est pas modifié.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root
cd "$DOSSIER_IMAC"
command -v docker >/dev/null || die "Docker est absent. Lancez 01-apres-installation.sh."

COMPOSE=(docker compose --env-file "$ENV_FILE" -f "${DOSSIER_IMAC}/docker-compose.yml")
MDP_FICHIER="${DOSSIER_IMAC}/mots-de-passe.txt"
KIOSQUE_JETON="/home/ecran/.config/secondbrain-token"

msg "1/7 Fichier .env"
if [ ! -f "$ENV_FILE" ]; then
  cp "${DOSSIER_IMAC}/.env.example" "$ENV_FILE"
  ok ".env créé à partir de .env.example."
fi
chmod 600 "$ENV_FILE"

# Nom et adresse Tailscale
if [ "$(env_get TS_HOST)" = "CHANGE_ME" ]; then
  DNS="$(tailscale status --json 2>/dev/null | python3 -c 'import sys,json; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
  [ -n "$DNS" ] || die "Tailscale n'est pas connecté. Lancez 02-wifi.sh, ou mettez TS_HOST dans .env."
  env_set TS_HOST "$DNS"
  ok "TS_HOST = $DNS"
fi
TSIP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
if [ -n "$TSIP" ] && [ "$(env_get SB_TS_IP)" != "$TSIP" ]; then
  env_set SB_TS_IP "$TSIP"
  ok "SB_TS_IP = $TSIP"
fi

for cle in SB_NEXTCLOUD_PASSWORD PL_SECRET_KEY PL_ADMIN_PASSWORD; do
  if [ "$(env_get "$cle")" = "CHANGE_ME" ]; then
    env_set "$cle" "$(secret 24)"
    ok "$cle généré."
  fi
done

# Jetons du Hub : un par personne + un pour l'écran
IFS=',' read -r -a ADULTES <<< "$(env_get FAMILLE_ADULTES)"
IFS=',' read -r -a ENFANTS <<< "$(env_get FAMILLE_ENFANTS)"
if [ "${#ADULTES[@]}" -eq 0 ] || [ -z "${ADULTES[0]}" ]; then die "FAMILLE_ADULTES est vide dans .env."; fi
if env_get SB_USERS | grep -q CHANGE_ME; then
  if [ -s "$KIOSQUE_JETON" ]; then
    JETON_ECRAN="$(cat "$KIOSQUE_JETON")"
  else
    warn "Jeton du kiosque absent (03-ecran-kiosque.sh pas encore lancé) : jeton aléatoire."
    JETON_ECRAN="$(secret 24)"
  fi
  LISTE=""
  premier=1
  for a in "${ADULTES[@]}"; do
    role="adulte"
    if [ "$premier" -eq 1 ]; then role="admin"; fi
    premier=0
    LISTE+="${a}:${role}:$(secret 20),"
  done
  for e in "${ENFANTS[@]}"; do
    [ -n "$e" ] && LISTE+="${e}:enfant:$(secret 20),"
  done
  LISTE+="ecran:enfant:${JETON_ECRAN}"
  env_set SB_USERS "$LISTE"
  ok "Jetons du Hub créés (voir SB_USERS dans .env)."
fi

DATA_ROOT="$(env_get SB_DATA_ROOT)"; DATA_ROOT="${DATA_ROOT:-/srv/secondbrain}"
CONSUME="$(env_get SB_CONSUME_DIR)"; CONSUME="${CONSUME:-${DATA_ROOT}/consume}"
PL_UID="$(env_get PL_UID)"; PL_UID="${PL_UID:-1000}"

msg "2/7 Dossiers de données"
mkdir -p "${DATA_ROOT}"/{hub,ntfy,radicale/collections,paperless/data,paperless/media,paperless/export} "$CONSUME"
chown -R 2999:2999 "${DATA_ROOT}/radicale"
chown "${PL_UID}:${PL_UID}" "$CONSUME"
ok "Dossiers prêts dans ${DATA_ROOT}."

msg "3/7 Comptes Radicale"
touch "${DOSSIER_IMAC}/radicale/users"
touch "$MDP_FICHIER"; chmod 600 "$MDP_FICHIER"
ajouter_utilisateur() {
  local nom="$1" mdp="${2:-}"
  if grep -q "^${nom}:" "${DOSSIER_IMAC}/radicale/users"; then return 0; fi
  if [ -z "$mdp" ]; then mdp="$(secret 12)"; fi
  # Le mot de passe passe par l'entrée standard (jamais dans la liste des processus).
  printf '%s' "$mdp" | docker run --rm -i httpd:2.4-alpine htpasswd -niB "$nom" >> "${DOSSIER_IMAC}/radicale/users"
  printf '%s : %s\n' "$nom" "$mdp" >> "$MDP_FICHIER"
  ok "Compte ${nom} créé."
}
ajouter_utilisateur "$(env_get SB_NEXTCLOUD_USER)" "$(env_get SB_NEXTCLOUD_PASSWORD)"
for u in "${ADULTES[@]}" "${ENFANTS[@]}" ecran; do
  [ -n "$u" ] && ajouter_utilisateur "$u"
done
ADULTES_REGEX="$(IFS='|'; echo "${ADULTES[*]}")"
sed "s/__ADULTES__/${ADULTES_REGEX}/" "${DOSSIER_IMAC}/radicale/rights.modele" > "${DOSSIER_IMAC}/radicale/rights"
chown 2999:2999 "${DOSSIER_IMAC}/radicale/users" "${DOSSIER_IMAC}/radicale/rights"
chmod 640 "${DOSSIER_IMAC}/radicale/users"; chmod 644 "${DOSSIER_IMAC}/radicale/rights"
ok "Mots de passe des comptes : ${MDP_FICHIER} (gardez-le en lieu sûr, puis supprimez-le)."

msg "4/7 Démarrage des services (le premier lancement est long)"
"${COMPOSE[@]}" up -d --build

attendre_sain() {
  local svc="$1" delai="${2:-600}" t=0 id etat
  id="$("${COMPOSE[@]}" ps -q "$svc")"
  [ -n "$id" ] || die "Le service $svc n'existe pas."
  while [ "$t" -lt "$delai" ]; do
    etat="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id")"
    case "$etat" in healthy|running) ok "$svc : prêt."; return 0 ;; esac
    sleep 5; t=$((t + 5))
  done
  die "$svc n'est pas prêt après ${delai} s. Voir : docker compose logs $svc"
}

msg "5/7 Attente des services"
for s in radicale pl-redis hub ntfy paperless caddy; do attendre_sain "$s"; done

msg "6/7 Agendas et listes Radicale"
FAMILLE="$(env_get SB_NEXTCLOUD_USER)"
FAMILLE_MDP="$(env_get SB_NEXTCLOUD_PASSWORD)"
BASE="http://127.0.0.1:5232/${FAMILLE}"
# curl lit les identifiants dans un fichier de config : rien dans la liste des processus.
CURLCFG="$(mktemp)"; trap 'rm -f "$CURLCFG"' EXIT
printf 'user = "%s:%s"\n' "$FAMILLE" "$FAMILLE_MDP" > "$CURLCFG"
# Une première requête crée l'espace "famille" s'il n'existe pas.
curl -s -o /dev/null -K "$CURLCFG" -X PROPFIND -H 'Depth: 0' "${BASE}/" || true
creer_collection() {  # slug, nom affiché, composant (VEVENT|VTODO)
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' -K "$CURLCFG" -X MKCALENDAR \
    -H 'Content-Type: application/xml; charset=utf-8' \
    --data "<?xml version=\"1.0\" encoding=\"UTF-8\"?><C:mkcalendar xmlns:D=\"DAV:\" xmlns:C=\"urn:ietf:params:xml:ns:caldav\"><D:set><D:prop><D:displayname>${2}</D:displayname><C:supported-calendar-component-set><C:comp name=\"${3}\"/></C:supported-calendar-component-set></D:prop></D:set></C:mkcalendar>" \
    "${BASE}/${1}/")"
  case "$code" in
    201) ok "Créé : ${2}" ;;
    405|409) ok "Existe déjà : ${2}" ;;
    *) warn "Création de « ${2} » : code HTTP ${code}. Vérifiez : docker compose logs radicale" ;;
  esac
}
creer_collection taches "Tâches" VTODO
creer_collection courses "Courses" VTODO
creer_collection rappels "Rappels" VTODO
creer_collection agenda-famille "Agenda famille" VEVENT

msg "7/7 Jetons Paperless et ntfy (première fois seulement)"
RELANCER=0
if [ -z "$(env_get SB_PAPERLESS_TOKEN)" ]; then
  TOK="$("${COMPOSE[@]}" exec -T paperless python3 manage.py drf_create_token "$(env_get PL_ADMIN_USER)" 2>/dev/null | tail -n 1 | sed -E 's/.*[Tt]oken (.*)/\1/' | tr -d '[:space:]' || true)"
  if [ -n "$TOK" ]; then env_set SB_PAPERLESS_TOKEN "$TOK"; RELANCER=1; ok "Jeton Paperless créé."
  else warn "Jeton Paperless non créé. Créez-le dans Paperless (Mon profil) et mettez-le dans .env."; fi
fi
if [ -z "$(env_get SB_NTFY_TOKEN)" ]; then
  NTFY_PW="$(secret 12)"
  "${COMPOSE[@]}" exec -T -e NTFY_PASSWORD="$NTFY_PW" ntfy ntfy user add --role=admin hub >/dev/null 2>&1 || true
  TOK="$("${COMPOSE[@]}" exec -T ntfy ntfy token add hub 2>/dev/null | grep -o 'tk_[a-z0-9]*' | head -n 1 || true)"
  if [ -n "$TOK" ]; then
    env_set SB_NTFY_TOKEN "$TOK"; RELANCER=1; ok "Jeton ntfy créé."
    printf 'ntfy (compte hub) : %s\n' "$NTFY_PW" >> "$MDP_FICHIER"
  else warn "Jeton ntfy non créé. Voir docs/04-INSTALLATION.md."; fi
fi
if [ "$RELANCER" -eq 1 ]; then "${COMPOSE[@]}" up -d hub; attendre_sain hub 120; fi

echo
ok "Tout est démarré."
echo "    Hub (téléphone) : https://$(env_get TS_HOST)/"
echo "    Paperless       : https://$(env_get TS_HOST):8443/  (compte $(env_get PL_ADMIN_USER), mot de passe dans .env)"
echo "    Radicale        : https://$(env_get TS_HOST):5233/"
echo "    Dépôt de documents : ${CONSUME}"
