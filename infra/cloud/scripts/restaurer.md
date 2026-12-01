# Restaurer le serveur en ligne depuis la sauvegarde (iMac)

Cas : le serveur est perdu ou à refaire (Oracle ou Hetzner). Vous avez la fiche de secours
(phrase du disque, mot de passe restic, compte Tailscale) et l'iMac allumé.

## 1. Nouveau serveur
1. Créez la machine (voir docs/10-SERVEUR-EN-LIGNE.md, parties C et H).
2. `git clone` du dépôt SecondBrain, puis `cd SecondBrain/infra/cloud/scripts`.
3. `sudo ./01-preparer-serveur.sh` (rejoignez Tailscale ; supprimez l'ancienne machine
   dans la console Tailscale pour retrouver le même nom).
4. `sudo ./02-volume-chiffre.sh /dev/<disque>` : nouvelle phrase secrète possible.

## 2. Récupérer les données
```bash
sudo -i
export RESTIC_REPOSITORY='rest:http://serveur:MOT_DE_PASSE_IMAC@imac-ecran:8000/serveur/secondbrain/'
export RESTIC_PASSWORD='mot de passe restic de la fiche de secours'
restic snapshots                                   # liste des sauvegardes
restic restore latest --tag secondbrain --target /srv/secondbrain-restauration
```
Les fichiers restaurés gardent leur chemin : `/srv/secondbrain-restauration/srv/secondbrain/...`
et `.../etc/secondbrain/volume.conf` (inutile : le nouveau disque a son propre UUID).

## 3. Remettre en place
```bash
R=/srv/secondbrain-restauration/srv/secondbrain
rsync -aH --exclude backup-dumps "$R"/ /srv/secondbrain/        # données, config/.env, restic.env
chown -R 33:33 /srv/secondbrain/nextcloud /srv/secondbrain/paperless
cd /home/ubuntu/SecondBrain/infra/cloud
ln -sfn /srv/secondbrain/config/.env .env
docker compose up -d nc-db pl-db nc-redis pl-redis
```
Attendez 20 secondes, puis chargez les bases (les dossiers PostgreSQL ne sont pas sauvegardés) :
```bash
gunzip -c "$R/backup-dumps/nextcloud.sql.gz" | docker compose exec -T nc-db psql -U nextcloud -d nextcloud
gunzip -c "$R/backup-dumps/paperless.sql.gz" | docker compose exec -T pl-db psql -U paperless -d paperless
docker compose up -d
```
Si les bases ne sont pas vides, videz-les d'abord :
`docker compose exec -T nc-db psql -U nextcloud -d postgres -c 'DROP DATABASE nextcloud; CREATE DATABASE nextcloud OWNER nextcloud;'`
(même chose pour `paperless`).

## 4. Finir
1. `sudo ./scripts/03-demarrer.sh` (réactive `tailscale serve`, garde le .env existant).
2. `sudo ./scripts/sauvegarde.sh --installer` (le fichier restic.env restauré est conservé).
3. Vérifiez : connexion Nextcloud, recherche Paperless, écran Hub.
4. Supprimez `/srv/secondbrain-restauration`.

Plan B pour Paperless seul : `docker compose exec paperless document_importer ../export`
(les exports sont dans `paperless/export`).
