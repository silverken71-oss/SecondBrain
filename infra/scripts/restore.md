# Restauration (restic)

Faites ceci sur le PC de remplacement, après avoir installé Docker et branché le disque de sauvegarde.
Il faut le mot de passe restic (`RESTIC_PASSWORD`). Sans lui, la sauvegarde est illisible.

1. Installer restic : `sudo apt install restic`
2. Variables :
   ```bash
   export RESTIC_REPOSITORY=/mnt/sauvegarde/secondbrain-restic
   export RESTIC_PASSWORD='...'
   ```
3. Lister : `restic snapshots`
4. Restaurer le dernier état dans un dossier vide (adaptez le chemin des données) :
   ```bash
   sudo restic restore latest --target /
   ```
   Les chemins d'origine sont recréés (`/srv/secondbrain`, `.env`, compose).
   Pour un test sans risque : `--target /tmp/test-restore`.
5. Lancer **uniquement** les bases vides :
   ```bash
   cd infra && docker compose up -d nc-db pl-db
   ```
6. Recharger les dumps :
   ```bash
   gunzip -c /srv/secondbrain/backup-dumps/nextcloud.sql.gz | docker compose exec -T nc-db psql -U nextcloud -d nextcloud
   gunzip -c /srv/secondbrain/backup-dumps/paperless.sql.gz | docker compose exec -T pl-db psql -U paperless -d paperless
   ```
   Si la base contient déjà des tables, la vider d'abord :
   `docker compose exec nc-db psql -U nextcloud -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'`
7. Tout démarrer : `docker compose up -d`
8. Nextcloud : `docker compose exec -u www-data nextcloud php occ maintenance:mode --off`
   puis `php occ files:scan --all`.
9. Vérifier : se connecter, ouvrir un document, relancer `scripts/backup.sh`.

Test conseillé : restaurer dans `/tmp/test-restore` deux fois par an.
