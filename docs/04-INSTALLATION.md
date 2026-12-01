# Installation — SecondBrain

Ce guide est écrit en phrases courtes. Faites une action à la fois.
Les étapes marquées **Action humaine** ne peuvent pas être automatisées.

## 1. Matériel

| Besoin | Minimum |
|---|---|
| PC ou mini-PC existant, allumé en continu | Linux, 64 bits |
| Mémoire (RAM) sans IA locale | **8 Go** |
| Mémoire (RAM) avec Ollama | **16 Go** (petit modèle, ex. `qwen2.5:3b`) |
| Disque interne | 128 Go libres, SSD conseillé |
| Disque externe (sauvegarde) | Au moins 2 × la taille des données |
| Coût | 0 € par mois |

Pas de PC à la maison ? Option gratuite : Oracle Cloud « Always Free ».
Attention : vos documents sont alors chez un tiers. Ne mettez pas les documents sensibles. Chiffrez le disque. Préférez le PC maison.

## 2. Installer Linux et Docker

1. Installez Ubuntu Server 24.04 (ou Debian 12) sur le PC.
2. Cochez le chiffrement du disque (LUKS) pendant l'installation.
3. Mettez à jour : `sudo apt update && sudo apt upgrade -y`
4. Installez Docker : suivez https://docs.docker.com/engine/install/ubuntu/
5. Ajoutez votre utilisateur au groupe docker : `sudo usermod -aG docker $USER`
6. Fermez la session, puis rouvrez-la.
7. Testez : `docker run --rm hello-world`
8. Installez git et restic : `sudo apt install -y git restic`

## 3. Installer Tailscale (accès à distance, gratuit)

Tailscale crée un réseau privé. **N'ouvrez aucun port sur la box.**

1. Créez un compte sur https://tailscale.com (offre gratuite).
2. Sur le PC : `curl -fsSL https://tailscale.com/install.sh | sh`
3. Sur le PC : `sudo tailscale up`
4. Ouvrez le lien affiché et connectez-vous.
5. Notez l'adresse du PC : `tailscale ip -4` (forme `100.x.y.z`).
6. Sur chaque téléphone (Android et iPhone) : installez l'appli **Tailscale** depuis le store.
7. Connectez-vous avec le même compte.
8. Pour les autres membres de la famille : invitez-les depuis la console Tailscale (Users), ou partagez le PC.

### Un nom pour les adresses

Les adresses seront `cloud.<TS_HOST>`, `docs.<TS_HOST>`, `hub.<TS_HOST>`, `notif.<TS_HOST>`.
`<TS_HOST>` doit être un nom qui pointe vers l'adresse `100.x.y.z`.

1. Créez un compte gratuit sur https://www.duckdns.org
2. Créez un nom, par exemple `famille-dupont`.
3. Mettez l'adresse `100.x.y.z` comme IP du nom.
4. Votre `TS_HOST` est alors `famille-dupont.duckdns.org`.

(Cette adresse privée n'est joignable que depuis votre réseau Tailscale.)

## 4. Installer SecondBrain

1. Récupérez le dépôt : `git clone <adresse-du-depot> SecondBrain && cd SecondBrain/infra`
2. Lancez : `sudo ./scripts/setup.sh`
3. Ouvrez `.env` : `nano .env`
4. Réglez `TS_HOST` (voir plus haut).
5. Réglez `SB_BIND_IP` avec l'adresse `100.x.y.z`.
6. Réglez `SB_DATA_ROOT` si le disque de données est ailleurs.
7. Réglez `SB_BACKUP_REPO` sur le chemin du disque externe monté.
8. Notez `RESTIC_PASSWORD` sur papier ou dans un coffre. **Sans lui, la sauvegarde est perdue.**
9. Démarrez : `docker compose up -d`
10. Avec IA locale : `docker compose --profile ia up -d`
11. Avec IA locale, téléchargez le modèle : `docker compose exec ollama ollama pull qwen2.5:3b`
12. Avec IA locale, dans `.env`, mettez `SB_OLLAMA_URL=http://ollama:11434`, puis `docker compose up -d`.
13. Attendez 3 minutes. Vérifiez : `docker compose ps` (tout est `healthy`).
14. Configurez Nextcloud : `./scripts/nextcloud-init.sh`
15. Configurez Paperless : `./scripts/paperless-init.sh`

Le Hub démarre en mode démo (`SB_DEMO=1`). Passez à `0` quand les comptes sont reliés.

## 5. Certificat HTTPS interne

Caddy signe lui-même les certificats. Chaque appareil doit lui faire confiance une fois.

1. Sur le PC, copiez le certificat racine :
   `docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt`
2. Envoyez `caddy-root.crt` à chaque téléphone (par exemple via un dossier Nextcloud, ou un câble).
3. **Android** : Paramètres > Sécurité > Chiffrement et identifiants > Installer un certificat > Certificat d'AC.
4. **iPhone** : ouvrez le fichier, installez le profil (Réglages > Général > VPN et gestion de l'appareil).
5. **iPhone** : Réglages > Général > Informations > Réglages des certificats > activez la confiance totale.
6. Sur les ordinateurs : importez le fichier dans le magasin de certificats du système.

## 6. Première connexion

1. Sur un téléphone avec Tailscale actif, ouvrez `https://cloud.<TS_HOST>`.
2. Connectez-vous avec `NC_ADMIN_USER` et `NC_ADMIN_PASSWORD` (lisez-les dans `.env`).
3. Changez le mot de passe de chaque compte (Paramètres > Sécurité).
4. Activez la double authentification (2FA) pour chaque adulte.
5. Ouvrez `https://docs.<TS_HOST>` : connectez-vous à Paperless.
6. Dans Paperless : Mon profil > Jeton API > copiez le jeton dans `SB_PAPERLESS_TOKEN` (`.env`).
7. Relancez : `docker compose up -d`

## 7. Téléphones

### Nextcloud (iPhone et Android)

1. Installez l'appli **Nextcloud** depuis le store.
2. Entrez l'adresse `https://cloud.<TS_HOST>`.
3. Connectez-vous avec votre compte.
4. Activez le chargement automatique des photos si vous le souhaitez.

### Android : agenda, tâches, contacts

1. Installez **DAVx5** (F-Droid ou Play Store, payant ou gratuit via F-Droid).
2. Ajoutez un compte : « Connexion avec URL et nom d'utilisateur ».
3. URL : `https://cloud.<TS_HOST>/remote.php/dav`
4. Cochez les calendriers « Tâches », « Courses », « Rappels » et l'agenda famille.
5. Installez **Tasks.org** (gratuit).
6. Dans Tasks.org : ajoutez la synchronisation « DAVx5 ».
7. Vérifiez que les listes apparaissent.

### iPhone : calendrier et rappels

1. Réglages > Calendrier > Comptes > Ajouter un compte > Autre.
2. Choisissez « Ajouter un compte CalDAV ».
3. Serveur : `cloud.<TS_HOST>`
4. Entrez votre nom d'utilisateur et votre mot de passe.
5. Activez **Calendriers** et **Rappels**.
6. Pour les contacts : « Ajouter un compte CardDAV », même serveur.

### Notifications (ntfy)

1. Installez l'appli **ntfy** (Android et iPhone).
2. Réglages > Serveur par défaut : `https://notif.<TS_HOST>`
3. Sur le PC, créez un compte : `docker compose exec ntfy ntfy user add --role=admin papa`
4. Donnez les droits : `docker compose exec ntfy ntfy access papa secondbrain rw`
5. Dans l'appli, connectez-vous puis abonnez-vous au sujet `secondbrain`.

### Hub (appli web)

1. Ouvrez `https://hub.<TS_HOST>` dans le navigateur du téléphone.
2. **Android (Chrome)** : menu ⋮ > « Ajouter à l'écran d'accueil ».
3. **iPhone (Safari)** : bouton Partager > « Sur l'écran d'accueil ».
4. Ouvrez l'icône. Entrez votre jeton personnel (`SB_USERS` dans `.env`).

## 8. Relier les comptes mail (action humaine)

Le Hub lit les mails. Il écrit seulement des **brouillons**. Il n'envoie jamais.

### Gmail

1. Activez la validation en 2 étapes sur votre compte Google.
2. Ouvrez https://myaccount.google.com/apppasswords
3. Créez un mot de passe d'application « SecondBrain ».
4. Copiez-le dans Paperless (Courrier > compte gmail) et dans la config du Hub.
5. Serveur : `imap.gmail.com`, port 993 (SSL).

### Université de Reims (univ-reims)

1. Le serveur est probablement Zimbra (service « Partage » de RENATER).
2. Réglages probables : IMAP `993` (SSL), SMTP `587` (STARTTLS).
3. Demandez à la DSI : « Puis-je utiliser un mot de passe d'application en IMAP, ou seulement l'authentification unique (SSO) ? »
4. Si la DSI refuse, relevez les mails à la main ou via une redirection autorisée. Ne contournez pas la règle.
5. Demandez aussi le nom exact du serveur IMAP.

### Hotmail / Outlook.com

Microsoft interdit le mot de passe simple en IMAP. Il faut OAuth2. **Action humaine.**

1. Allez sur https://portal.azure.com (compte gratuit).
2. Inscriptions d'applications > Nouvelle inscription.
3. Types de comptes : « Comptes personnels Microsoft uniquement ».
4. URI de redirection : `http://localhost` (type « Client public »).
5. Autorisations API : ajoutez `IMAP.AccessAsUser.All`, `offline_access`.
6. Notez l'**ID d'application (client)**.
7. Obtenez un jeton de rafraîchissement avec un outil comme `oauth2ms` ou `mutt_oauth2.py` (même méthode que Thunderbird).
8. Placez l'ID et le jeton dans la config du Hub (jamais dans Git).
9. Le jeton expire si on ne l'utilise pas pendant 90 jours : prévoyez un rappel.

### MadeForMed (agenda pro)

1. Demandez à l'équipe un lien **ICS** (agenda partagé en lecture).
2. Si vous l'avez : mettez-le dans `SB_ICS_URLS` (`.env`).
3. Sinon : ajoutez les rendez-vous à la main dans l'agenda.

## 9. Sauvegarde automatique

1. Branchez le disque externe. Montez-le (ex. `/mnt/sauvegarde`).
2. Premier essai : `./scripts/backup.sh`
3. Planifiez chaque nuit : `crontab -e` puis ajoutez
   `30 2 * * * /chemin/SecondBrain/infra/scripts/backup.sh >> /var/log/secondbrain-backup.log 2>&1`
4. Pour restaurer : lisez `infra/scripts/restore.md`.

## 10. Dépannage rapide

- Le site ne s'ouvre pas : Tailscale est-il actif sur le téléphone ?
- Alerte de certificat : refaites la section 5.
- Un service est « unhealthy » : `docker compose logs <service>`.
- Paperless ne voit pas les fichiers : le dossier « À classer » existe-t-il dans Nextcloud ?
