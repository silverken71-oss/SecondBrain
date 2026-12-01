#!/usr/bin/env bash
# Sauvegarde chiffrée (restic) vers l'iMac, par Tailscale. Dépôt en AJOUT SEUL (append-only) :
# le serveur peut ajouter des copies mais ne peut ni effacer ni modifier les anciennes.
# Il n'y a donc volontairement PAS de "forget/prune" ici : voir docs/10-SERVEUR-EN-LIGNE.md (nettoyage mensuel côté iMac).
#
# Usage :
#   sudo ./sauvegarde.sh               lance une sauvegarde maintenant
#   sudo ./sauvegarde.sh --installer   prépare les mots de passe et installe les minuteurs systemd
#   sudo ./sauvegarde.sh --maintenance entretien léger hebdomadaire (lancé par systemd)
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_root "$@"

SELF="$CLOUD_DIR/scripts/sauvegarde.sh"
STATE_DIR="/var/lib/secondbrain"
IMAC_HOST="${IMAC_HOST:-imac-ecran}"
IMAC_PORT="${IMAC_PORT:-8000}"
IMAC_USER="${IMAC_USER:-serveur}"

installer() {
  is_unlocked || die "Disque verrouillé : lancez d'abord deverrouiller.sh."
  command -v restic >/dev/null 2>&1 || die "restic absent : lancez 01-preparer-serveur.sh."
  mkdir -p "$CONFIG_DIR" "$STATE_DIR"
  chmod 700 "$CONFIG_DIR"

  if [ -f "$RESTIC_ENV_FILE" ]; then
    log "Réglages restic déjà présents : $RESTIC_ENV_FILE (conservés)."
  else
    local rest_pw="${REST_PASSWORD:-}"
    if [ -z "$rest_pw" ]; then
      echo "Mot de passe de l'utilisateur « $IMAC_USER » du serveur de sauvegarde de l'iMac"
      echo "(créé lors de la mise en place de l'iMac ; lettres et chiffres seulement)."
      printf 'Mot de passe : '
      read -rs rest_pw
      echo
    fi
    [[ "$rest_pw" =~ ^[A-Za-z0-9]+$ ]] || die "Mot de passe vide ou avec des caractères spéciaux (lettres et chiffres seulement)."
    local restic_pw
    restic_pw="$(gen_secret)$(gen_secret)"
    # Installation sans terminal : le mot de passe a déjà été montré sur la fiche de secours.
    [ ! -s "$CONFIG_DIR/restic.pass" ] || restic_pw="$(head -n1 "$CONFIG_DIR/restic.pass")"
    cat <<MSG

======================================================================
 MOT DE PASSE DU COFFRE DE SAUVEGARDE (restic) - AFFICHÉ UNE SEULE FOIS
 Écrivez-le MAINTENANT sur la « fiche de secours » (papier) :

     $restic_pw

 Sans ce mot de passe, les sauvegardes sont illisibles.
======================================================================
MSG
    printf 'Tapez OK quand c'"'"'est écrit sur papier : '
    read -r ok
    [ "$ok" = "OK" ] || die "Annulé : rien n'a été enregistré."
    umask 077
    cat >"$RESTIC_ENV_FILE" <<CONF
RESTIC_REPOSITORY=rest:http://$IMAC_USER:$rest_pw@$IMAC_HOST:$IMAC_PORT/$IMAC_USER/secondbrain/
RESTIC_PASSWORD=$restic_pw
CONF
    chmod 600 "$RESTIC_ENV_FILE"
    log "Réglages enregistrés sur le disque chiffré."
  fi

  log "Test de la connexion à l'iMac"
  set -a
  # shellcheck disable=SC1090
  . "$RESTIC_ENV_FILE"
  set +a
  if ! restic cat config >/dev/null 2>&1; then
    log "Création du dépôt de sauvegarde sur l'iMac"
    restic init || die "Impossible de joindre l'iMac ($IMAC_HOST:$IMAC_PORT). Vérifiez Tailscale et le serveur restic."
  fi
  log "Connexion à l'iMac : OK"

  log "Installation des minuteurs systemd"
  cat >/etc/systemd/system/secondbrain-sauvegarde.service <<UNIT
[Unit]
Description=SecondBrain - sauvegarde restic vers l'iMac
After=network-online.target docker.service tailscaled.service
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=$SELF
Nice=10
IOSchedulingClass=idle
UNIT
  cat >/etc/systemd/system/secondbrain-sauvegarde.timer <<'UNIT'
[Unit]
Description=SecondBrain - sauvegarde chaque nuit

[Timer]
OnCalendar=*-*-* 03:15:00
RandomizedDelaySec=10min
Persistent=true

[Install]
WantedBy=timers.target
UNIT
  cat >/etc/systemd/system/secondbrain-entretien.service <<UNIT
[Unit]
Description=SecondBrain - entretien léger hebdomadaire
After=docker.service

[Service]
Type=oneshot
ExecStart=$SELF --maintenance
UNIT
  cat >/etc/systemd/system/secondbrain-entretien.timer <<'UNIT'
[Unit]
Description=SecondBrain - entretien léger chaque semaine

[Timer]
OnCalendar=Sun *-*-* 04:30:00
RandomizedDelaySec=30min
Persistent=true

[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload
  systemctl enable --now secondbrain-sauvegarde.timer secondbrain-entretien.timer
  systemctl list-timers 'secondbrain-*' --no-pager || true
  log "Installé. Lancez un premier essai : sudo $SELF"
}

entretien() {
  is_unlocked || { log "Disque verrouillé : entretien ignoré."; return 0; }
  load_env
  log "Entretien : nettoyage des anciennes images Docker"
  docker image prune -f >/dev/null
  log "Entretien : petite question à l'IA locale (garde le modèle en forme)"
  dc exec -T ollama ollama run "${OLLAMA_MODEL:-qwen2.5:3b}" "Réponds seulement : bonjour." >/dev/null 2>&1 \
    || warn "Ollama n'a pas répondu."
  log "Entretien terminé."
}

sauvegarder() {
  is_unlocked || die "Disque verrouillé : sauvegarde impossible. Lancez deverrouiller.sh."
  [ -f "$RESTIC_ENV_FILE" ] || die "Réglages absents. Lancez : sudo $SELF --installer"
  command -v restic >/dev/null 2>&1 || die "restic absent."
  load_env
  set -a
  # shellcheck disable=SC1090
  . "$RESTIC_ENV_FILE"
  set +a
  mkdir -p "$STATE_DIR"

  dumps="$DATA_ROOT/backup-dumps"
  mkdir -p "$dumps"
  chmod 700 "$dumps"

  maintenance_off() { occ maintenance:mode --off >/dev/null 2>&1 || true; }
  trap maintenance_off EXIT

  log "Nextcloud en mode maintenance (courte durée)"
  occ maintenance:mode --on >/dev/null

  log "Copie de la base Nextcloud (pg_dump)"
  dc exec -T nc-db pg_dump -U nextcloud -d nextcloud | gzip >"$dumps/nextcloud.sql.gz.tmp"
  mv "$dumps/nextcloud.sql.gz.tmp" "$dumps/nextcloud.sql.gz"
  log "Copie de la base Paperless (pg_dump)"
  dc exec -T pl-db pg_dump -U paperless -d paperless | gzip >"$dumps/paperless.sql.gz.tmp"
  mv "$dumps/paperless.sql.gz.tmp" "$dumps/paperless.sql.gz"
  log "Export des documents Paperless (document_exporter)"
  dc exec -T paperless document_exporter ../export -c -d --no-progress-bar >/dev/null

  log "Sauvegarde restic vers $IMAC_HOST"
  # Les dossiers PostgreSQL bruts et les modèles IA sont exclus : les dumps suffisent.
  restic backup "$DATA_ROOT" "$CONF_DIR" \
    --exclude "$DATA_ROOT/postgres-nc" --exclude "$DATA_ROOT/postgres-pl" \
    --exclude "$DATA_ROOT/ollama" --tag secondbrain

  maintenance_off
  trap - EXIT

  log "Vérification légère du dépôt"
  restic check
  date -Is >"$STATE_DIR/derniere-sauvegarde"
  log "Sauvegarde terminée."
}

case "${1:-}" in
  --installer) installer ;;
  --maintenance) entretien ;;
  "") sauvegarder ;;
  *) die "Option inconnue : $1 (utilisez --installer, --maintenance ou rien)." ;;
esac
