#!/usr/bin/env bash
# Entretien mensuel (root, sur l'iMac). C'est le SEUL endroit où les anciennes
# sauvegardes sont effacées : le serveur en ligne ne peut pas le faire.
# Garde 7 jours, 4 semaines, 12 mois. Puis vérifie le dépôt.
# Le mot de passe du dépôt restic est tapé ici, jamais écrit sur le disque.
set -euo pipefail
# shellcheck source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
exiger_root

COFFRE_USER=coffre
REPO=/srv/coffre/serveur/secondbrain   # --private-repos : le compte « serveur » écrit sous /serveur/

command -v restic >/dev/null || die "restic est absent. Lancez d'abord 01-apres-installation.sh."
[ -d "$REPO" ] || die "Dépôt introuvable : ${REPO}. Le serveur en ligne n'a encore rien envoyé."

msg "Mot de passe du dépôt restic"
read -r -s -p "Mot de passe du dépôt (celui du serveur en ligne) : " RESTIC_PASSWORD
echo
[ -n "$RESTIC_PASSWORD" ] || die "Mot de passe vide."
export RESTIC_PASSWORD
export RESTIC_REPOSITORY="$REPO"
# Les commandes tournent sous l'utilisateur ${COFFRE_USER} (propriétaire des fichiers).
restic_coffre() { runuser -u "$COFFRE_USER" -- restic "$@"; }

msg "Sauvegardes présentes"
restic_coffre snapshots --compact || die "Mot de passe faux ou dépôt illisible."

msg "Nettoyage : 7 jours, 4 semaines, 12 mois (peut durer longtemps)"
restic_coffre forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune
ok "Nettoyage terminé."

msg "Vérification du dépôt"
restic_coffre check
ok "Dépôt sain."

unset RESTIC_PASSWORD
df -h /srv/coffre | tail -n 1
msg "Terminé. Prochain entretien dans un mois."
