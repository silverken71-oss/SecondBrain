# Sécurité — SecondBrain

Ce document dit quoi protéger, comment, et que faire en cas de problème.

## 1. Risques (modèle de menaces)

| Risque | Exemple | Mesure principale |
|---|---|---|
| Vol du PC | Cambriolage | Disque chiffré (LUKS), sauvegarde chiffrée hors du PC |
| Fuite via l'IA | Un document de santé envoyé à une IA externe | Règle de sensibilité : IA locale ou aucune IA |
| Hameçonnage (phishing) | Faux mail qui demande un mot de passe | 2FA, brouillons jamais envoyés, relecture humaine |
| Téléphone perdu | Téléphone volé avec les applis ouvertes | Code de verrouillage, retrait des accès (voir section 5) |
| Accès enfant | Un enfant ouvre ou supprime un document | Droits minimaux (rôle `enfant`) |
| Attaque depuis Internet | Scan des ports de la box | Aucun port ouvert, accès par Tailscale |

## 2. Mesures

### Réseau

1. Aucun port n'est ouvert sur la box.
2. Seul Caddy écoute, sur l'adresse Tailscale (`SB_BIND_IP`) ou `127.0.0.1`.
3. Tous les autres services sont sur un réseau Docker interne.
4. Réglez les ACL Tailscale (console > Access controls) : seuls les appareils de la famille atteignent le PC, et seulement les ports 443 et 80.
5. Activez l'expiration des clés d'appareil dans Tailscale.
6. Ne partagez pas le PC avec des inconnus.

### Disque et sauvegarde

1. Chiffrez le disque du PC avec LUKS à l'installation.
2. Chiffrez le disque externe (`cryptsetup luksFormat`) ou laissez restic le chiffrer (il le fait).
3. Règle **3-2-1** : 3 copies, 2 supports différents, 1 copie hors de la maison.
4. Copie 1 : le PC. Copie 2 : le disque externe (`backup.sh`). Copie 3 : un second disque chez un proche, copié chaque mois.
5. Gardez `RESTIC_PASSWORD` hors du PC (papier dans un lieu sûr).
6. Testez une restauration deux fois par an.

### Comptes et secrets

1. Les secrets sont dans `infra/.env` (droits 600). Jamais dans Git.
2. Un mot de passe différent par service. `setup.sh` les génère.
3. Activez la 2FA (TOTP) Nextcloud pour chaque adulte.
4. Utilisez des mots de passe d'application pour les mails. Jamais le mot de passe principal.
5. Un jeton Hub par personne (`SB_USERS`). On peut en retirer un sans toucher aux autres.
6. Changez les mots de passe si une personne quitte la famille ou perd un appareil.

### Droits minimaux pour les enfants

1. Rôle `enfant` dans le Hub : lecture, courses et leurs propres tâches.
2. Compte Nextcloud dans le groupe `enfants`, sans droit de suppression partagée.
3. Pas d'accès à Paperless ni aux mails.
4. Pas de droit d'administration.

### Intelligence artificielle

1. Règle : un document **sensible** ne va jamais à une IA externe.
2. Sensible = étiquette `sensible`, ou santé, impôts, banque, identité, enfants mineurs, mots de passe.
3. Un document sensible utilise Ollama (local). Sans Ollama, aucune IA n'est utilisée.
4. Un document non sensible peut utiliser Claude (clé `ANTHROPIC_API_KEY`).
5. Le journal du Hub garde le fournisseur et le niveau. Jamais le contenu.
6. Dans Paperless, ajoutez l'étiquette `sensible` en cas de doute.

### Brouillons

1. Le Hub enregistre des brouillons de mail.
2. Il **n'envoie jamais** un mail.
3. Une personne relit chaque brouillon, puis envoie elle-même.
4. Ne cliquez jamais sur un lien d'un brouillon sans le vérifier.

## 3. Routine de mise à jour (une fois par mois)

Cochez chaque ligne.

- [ ] `sudo apt update && sudo apt upgrade -y`, puis redémarrer si demandé.
- [ ] `cd infra && docker compose pull && docker compose up -d`
- [ ] `docker compose ps` : tous les services sont `healthy`.
- [ ] Nextcloud : Paramètres > Vue d'ensemble : aucun avertissement.
- [ ] Nextcloud : mettre à jour les applis (Applications > Mises à jour).
- [ ] `docker image prune -f`
- [ ] Vérifier que `backup.sh` a réussi (log) et que le disque externe n'est pas plein.
- [ ] Copier la sauvegarde sur le disque hors maison (copie 3).
- [ ] Tailscale : supprimer les appareils inconnus ou anciens.
- [ ] Relire la liste des comptes Nextcloud et des jetons Hub.
- [ ] Tous les 6 mois : test de restauration.
- [ ] Tous les 3 mois : vérifier le jeton OAuth Hotmail.

## 4. Si un secret fuit

1. Changez le mot de passe concerné dans `.env`.
2. Relancez : `docker compose up -d`.
3. Pour une clé Anthropic : révoquez-la dans la console, créez-en une autre.
4. Pour un mot de passe mail : révoquez le mot de passe d'application.

## 5. Téléphone perdu ou volé

Faites dans cet ordre.

1. Localisez et verrouillez le téléphone (Localiser mon iPhone / Localiser mon appareil Google).
2. Si le téléphone ne revient pas : effacez-le à distance.
3. Console Tailscale : retirez (Remove) l'appareil. Il perd l'accès au PC tout de suite.
4. Nextcloud : Paramètres > Sécurité > Appareils et sessions : révoquez toutes les sessions et mots de passe d'application du téléphone.
5. Changez le mot de passe Nextcloud de la personne.
6. Retirez le jeton de la personne dans `SB_USERS` (`.env`), puis `docker compose up -d hub`.
7. ntfy : supprimez l'utilisateur ou changez son mot de passe.
8. Changez les mots de passe des comptes mail ouverts sur le téléphone.
9. Prévenez l'opérateur : blocage de la carte SIM.
10. Notez la date. Surveillez les connexions inhabituelles pendant 30 jours.

## 6. Si le PC est volé

1. Le disque est chiffré (LUKS) : les données sont illisibles sans la phrase de passe.
2. Retirez le PC de la console Tailscale.
3. Changez tous les mots de passe mail et la clé Anthropic.
4. Restaurez sur un autre PC (`infra/scripts/restore.md`).
5. Déclarez le vol à la police.
