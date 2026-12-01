#!/usr/bin/env bash
# Étape 3 : génère les secrets, démarre tous les services, charge le modèle IA,
# active le HTTPS Tailscale et configure Nextcloud et Paperless.
# Idempotent : on peut le relancer (le .env existant n'est jamais écrasé).
# Prérequis : étapes 1 et 2 faites, disque déverrouillé, Tailscale connecté.
# Usage : sudo ./03-demarrer.sh
# Variables facultatives (service web unlock.py) : SB_USERS_OVERRIDE, SB_FAMILY_OVERRIDE (à la création du .env),
#   SB_OLLAMA_BACKGROUND=1 (modèle IA téléchargé en arrière-plan).
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

command -v docker >/dev/null 2>&1 || die "Docker absent : lancez 01-preparer-serveur.sh."
command -v tailscale >/dev/null 2>&1 || die "Tailscale absent : lancez 01-preparer-serveur.sh."
command -v jq >/dev/null 2>&1 || die "jq absent : lancez 01-preparer-serveur.sh."
is_unlocked || die "Le disque chiffré n'est pas monté. Lancez 02-volume-chiffre.sh ou deverrouiller.sh."

# --- Nom Tailscale de la machine (ex. serveur.tail1234.ts.net) ---
TS_NAME_FULL="$(tailscale status --json 2>/dev/null | jq -r '.Self.DNSName // empty' | sed 's/\.$//')"
[ -n "$TS_NAME_FULL" ] || die "Tailscale n'est pas connecté (sudo tailscale up --ssh)."
log "Nom Tailscale : $TS_NAME_FULL"

# --- .env : stocké sur le disque chiffré, lien dans infra/cloud ---
mkdir -p "$CONFIG_DIR"
chmod 700 "$CONFIG_DIR"
if [ -f "$REAL_ENV_FILE" ]; then
  log ".env existe déjà : conservé."
else
  [ -f "$CLOUD_DIR/.env.example" ] || die ".env.example introuvable."
  tmp="$(mktemp)"
  while IFS= read -r line || [ -n "$line" ]; do
    while [[ "$line" == *CHANGE_ME* ]]; do
      line="${line/CHANGE_ME/$(gen_secret)}"
    done
    printf '%s\n' "$line" >>"$tmp"
  done <"$CLOUD_DIR/.env.example"
  install -m 600 "$tmp" "$REAL_ENV_FILE"
  rm -f "$tmp"
  log ".env créé avec des secrets aléatoires : $REAL_ENV_FILE (droits 600)."
  # Mode sans terminal (unlock.py) : utilisateurs du Hub fournis par l'environnement, jamais en argument.
  if [ -n "${SB_USERS_OVERRIDE:-}" ]; then
    tmp="$(mktemp)"
    awk 'BEGIN{u=ENVIRON["SB_USERS_OVERRIDE"];f=ENVIRON["SB_FAMILY_OVERRIDE"]}
         /^SB_USERS=/{print "SB_USERS=" u; next}
         /^SB_FAMILY=/{print "SB_FAMILY=" f; next}
         {print}' "$REAL_ENV_FILE" >"$tmp"
    install -m 600 "$tmp" "$REAL_ENV_FILE"
    rm -f "$tmp"
    log "SB_USERS et SB_FAMILY réglés depuis l'installation web."
  fi
fi
chmod 600 "$REAL_ENV_FILE"
# Met à jour TS_HOST s'il a changé
if ! grep -qx "TS_HOST=$TS_NAME_FULL" "$REAL_ENV_FILE"; then
  sed -i "s|^TS_HOST=.*|TS_HOST=$TS_NAME_FULL|" "$REAL_ENV_FILE"
  log "TS_HOST réglé sur $TS_NAME_FULL"
fi
ln -sfn "$REAL_ENV_FILE" "$ENV_FILE"
load_env

# --- Dossiers de données (sur le disque chiffré) ---
root="${SB_DATA_ROOT:?SB_DATA_ROOT manquant}"
[ "$root" = "$DATA_ROOT" ] || die "SB_DATA_ROOT doit valoir $DATA_ROOT (disque chiffré)."
log "Création des dossiers dans $root"
mkdir -p "$root"/{postgres-nc,postgres-pl,hub,ntfy,ollama,backup-dumps} \
         "$root"/nextcloud/{html,data} \
         "$root"/paperless/{data,media,export} \
         "${SB_CONSUME_DIR:?SB_CONSUME_DIR manquant}"
chown -R 33:33 "$root/nextcloud" "$root/paperless"
chmod 700 "$root/backup-dumps"

log "Vérification de la configuration"
dc config -q
log "Téléchargement et construction des images (plusieurs minutes)"
dc pull --ignore-buildable
dc build hub
log "Démarrage des services"
dc up -d

wait_healthy() { # wait_healthy SERVICE [secondes]
  local svc="$1" max="${2:-600}" waited=0 cid state
  while [ "$waited" -lt "$max" ]; do
    cid="$(dc ps -q "$svc" 2>/dev/null || true)"
    if [ -n "$cid" ]; then
      state="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || true)"
      if [ "$state" = "healthy" ] || [ "$state" = "running" ]; then
        log "  $svc : prêt"
        return 0
      fi
    fi
    sleep 5
    waited=$((waited + 5))
  done
  die "$svc ne devient pas prêt. Voir : docker compose logs $svc"
}
log "Attente des services"
for svc in nc-db pl-db nextcloud paperless hub ntfy ollama; do wait_healthy "$svc"; done

# --- Modèle IA local ---
model="${OLLAMA_MODEL:-qwen2.5:3b}"
if dc exec -T ollama ollama list | awk 'NR>1{print $1}' | grep -qx "$model"; then
  log "Modèle IA $model : déjà présent."
else
  if [ "${SB_OLLAMA_BACKGROUND:-0}" = "1" ]; then
    log "Téléchargement du modèle IA $model en arrière-plan (journal : /var/log/secondbrain-ollama.log)"
    nohup docker compose --project-directory "$CLOUD_DIR" -f "$CLOUD_DIR/docker-compose.yml" \
      exec -T ollama ollama pull "$model" >>/var/log/secondbrain-ollama.log 2>&1 &
  else
    log "Téléchargement du modèle IA $model"
    dc exec -T ollama ollama pull "$model"
  fi
fi

# --- HTTPS Tailscale (certificats *.ts.net valides) ---
log "HTTPS Tailscale (tailscale serve)"
if ! tailscale serve --bg --https=443 http://127.0.0.1:8080 >/dev/null 2>&1; then
  warn "tailscale serve a échoué. Activez « HTTPS Certificates » dans la console Tailscale (onglet DNS), puis relancez ce script."
else
  tailscale serve --bg --https=8443 http://127.0.0.1:8081 >/dev/null
  tailscale serve --bg --https=8444 http://127.0.0.1:8082 >/dev/null
  tailscale serve --bg --https=8445 http://127.0.0.1:8083 >/dev/null
  tailscale serve status || true
fi

# --- Nextcloud et Paperless : on réutilise les scripts de ../../scripts ---
# Ils chargent leur propre lib.sh : on leur en fournit une qui vise infra/cloud.
SRC_SCRIPTS="$(cd "$CLOUD_DIR/../scripts" && pwd)"
shim="$(mktemp -d)"
trap 'rm -rf "$shim"' EXIT
mkdir "$shim/scripts"
cp "$SRC_SCRIPTS/nextcloud-init.sh" "$SRC_SCRIPTS/paperless-init.sh" "$shim/scripts/"
{
  echo '# shellcheck shell=bash'
  printf 'export CLOUD_DIR=%q\n' "$CLOUD_DIR"
  printf '. %q\n' "$CLOUD_DIR/scripts/lib.sh"
} >"$shim/scripts/lib.sh"
log "Configuration de Nextcloud"
bash "$shim/scripts/nextcloud-init.sh"
log "Configuration de Paperless"
bash "$shim/scripts/paperless-init.sh"

cat <<MSG

==================== TERMINÉ ====================
Adresses (depuis un appareil connecté à Tailscale) :
  Hub        https://$TS_NAME_FULL
  Nextcloud  https://$TS_NAME_FULL:8443
  Paperless  https://$TS_NAME_FULL:8444
  ntfy       https://$TS_NAME_FULL:8445

Mots de passe : sudo cat $REAL_ENV_FILE   (ne les envoyez jamais par message)
À faire ensuite :
  1. Paperless : créez un jeton API, collez-le dans SB_PAPERLESS_TOKEN (.env),
     puis : cd $CLOUD_DIR && sudo docker compose up -d
  2. Sauvegardes : sudo ./scripts/sauvegarde.sh --installer
=================================================
MSG
