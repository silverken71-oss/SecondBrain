# Étape 1 : installer SecondBrain sur l'iMac léger

Ce guide installe Debian 13 et SecondBrain sur l'iMac 21,5" de 2013.
L'iMac reste branché au Wi-Fi. L'écran affiche le tableau de bord.

## A. Avant de commencer

**Attention : macOS et toutes les données de l'iMac seront effacés.**

Il vous faut :

- [ ] Une clé USB de 4 Go ou plus. Elle sera effacée.
- [ ] Un autre ordinateur avec Internet.
- [ ] Un téléphone Android et son câble USB.
- [ ] Le nom et le mot de passe du Wi-Fi de la maison.
- [ ] Un clavier et une souris pour l'iMac.
- [ ] Environ 1 h 30 de temps.

Le numéro de série de l'iMac n'est pas nécessaire.

## B. Créer la clé USB Debian

1. Sur l'autre ordinateur, ouvrez `https://www.debian.org/distrib/netinst`.
2. Cliquez sur « amd64 » sous « petite image d'installation ».
3. Attendez la fin du téléchargement. Le fichier s'appelle `debian-13.x.x-amd64-netinst.iso`.
4. Sur la même page, ouvrez le lien « SHA256SUMS ».
5. Calculez l'empreinte du fichier téléchargé.
   - Windows : `certutil -hashfile fichier.iso SHA256`
   - Mac ou Linux : `shasum -a 256 fichier.iso`
6. Comparez avec la ligne du même nom dans SHA256SUMS.
   - [ ] Les deux textes sont identiques. Sinon, téléchargez à nouveau.
7. Téléchargez balenaEtcher sur `https://etcher.balena.io`. Installez-le.
8. Branchez la clé USB.
9. Ouvrez Etcher. Cliquez sur « Flash from file ». Choisissez le fichier `.iso`.
10. Cliquez sur « Select target ». Choisissez la clé USB.
11. Cliquez sur « Flash! ». Attendez la fin.
12. Débranchez la clé.

## C. Démarrer l'iMac sur la clé

1. Éteignez l'iMac.
2. Branchez la clé USB sur l'iMac.
3. Appuyez sur le bouton marche.
4. Dès le « bong », maintenez la touche **⌥ Option** (aussi appelée Alt).
5. Attendez l'écran avec des disques.
6. Choisissez le disque orange « EFI Boot ». Appuyez sur Entrée.
7. Dans le menu Debian, choisissez « Install » (mode texte). Appuyez sur Entrée.

Conseils pour le clavier Apple :

- Le clavier est QWERTY au début. La lettre A est en A, mais M et Q changent de place.
- Sans souris : utilisez les flèches, Tab et Entrée.
- La touche Retour arrière efface. La touche Suppr est Fn + Retour arrière.

## D. Installer Debian

1. Branchez le téléphone Android à l'iMac avec le câble USB.
2. Sur le téléphone : Réglages → Réseau → Partage de connexion.
3. Activez « Partage via USB ».
4. Dans l'installateur, choisissez la langue « Français ».
5. Choisissez le pays « France ».
6. Choisissez le clavier « Français ». Pour un clavier Apple, essayez « Français (Macintosh) » s'il existe.
7. Choisissez l'interface réseau qui s'appelle `usb0` ou `enx…`.
   - Ne choisissez pas l'interface Wi-Fi.
8. Si l'installateur demande un nom de réseau Wi-Fi, choisissez « Ne pas configurer maintenant ».
9. Nom de machine : écrivez `secondbrain`.
10. Domaine : laissez vide.
11. Choisissez un mot de passe pour « root ». Notez-le.
12. Créez votre utilisateur normal et son mot de passe. Notez-les.
13. Partitionnement : choisissez « Assisté - utiliser un disque entier ».
14. Choisissez le disque de l'iMac.
15. Choisissez « Tout dans une seule partition ».
16. Choisissez « Terminer le partitionnement » puis « Oui » pour écrire les changements.
17. Miroir : pays « France », miroir `deb.debian.org`. Proxy : laissez vide.
18. Participation à l'étude de popularité : répondez « Non ».
19. Choix des logiciels. Cochez avec la barre Espace :
    - [x] serveur SSH
    - [x] utilitaires usuels du système
    - [ ] Décochez tout environnement de bureau.
    - [ ] Décochez « serveur web » et le reste.
20. GRUB : répondez « Oui » pour l'installer sur le disque principal.
21. Retirez la clé USB quand l'installateur le demande. Choisissez « Continuer ».
22. L'iMac redémarre. **Laissez le téléphone branché.**

## E. Après le redémarrage : lancer les scripts

Il n'y a pas de Wi-Fi au début. Le téléphone donne Internet.

1. Connectez-vous avec « root » et son mot de passe.
2. Vérifiez Internet : `ping -c 2 deb.debian.org`.
3. Installez git : `apt-get update && apt-get install -y git`.
4. Téléchargez SecondBrain : `git clone <URL_DU_DEPOT> /opt/SecondBrain`.
5. Entrez dans le dossier : `cd /opt/SecondBrain/infra/imac/scripts`.
6. Lancez : `./01-apres-installation.sh`. Attendez la fin (10 à 20 minutes).
7. Redémarrez : `reboot`. Reconnectez-vous en root ensuite.
8. Revenez dans le dossier : `cd /opt/SecondBrain/infra/imac/scripts`.
9. Lancez : `./02-wifi.sh`. Répondez au nom et au mot de passe du Wi-Fi.
10. Le script affiche un lien Tailscale. Ouvrez-le sur un autre appareil. Connectez-vous.
11. Débranchez le téléphone.
12. Vérifiez Internet : `ping -c 2 deb.debian.org`.
13. Lancez : `./03-ecran-kiosque.sh`.
14. Lancez : `./04-demarrer.sh`. Le premier lancement dure 15 à 30 minutes.
15. Notez les mots de passe : `cat /opt/SecondBrain/infra/imac/mots-de-passe.txt`.
16. Copiez ces mots de passe dans votre gestionnaire. Puis supprimez le fichier.
17. Lancez la sauvegarde quotidienne : `./sauvegarde.sh --installer`.
18. Copiez le mot de passe de sauvegarde : `cat /etc/secondbrain/restic-password`. Gardez-le hors de l'iMac.
19. Redémarrez : `reboot`.

Les scripts peuvent être relancés sans risque.

## F. Vérifier

- [ ] Après le redémarrage, le Wi-Fi se reconnecte seul : `nmcli device status`.
- [ ] Tous les services sont « healthy » : `docker ps`.
- [ ] L'écran de l'iMac affiche le tableau de bord.
- [ ] L'écran s'éteint après 5 minutes sans toucher.
- [ ] L'écran se rallume en bougeant la souris.
- [ ] `tailscale status` montre `secondbrain`.
- [ ] Sur le téléphone avec Tailscale, ouvrez `https://<nom Tailscale>/`. Le Hub s'affiche.

Pour trouver le nom Tailscale : `grep TS_HOST /opt/SecondBrain/infra/imac/.env`.

## G. Problèmes fréquents

**Pas de Wi-Fi après le redémarrage**

1. Lancez `lsmod | grep wl`. Si rien ne s'affiche, le pilote manque.
2. Lancez `dkms status`. Cherchez `broadcom-sta`.
3. Relancez `./01-apres-installation.sh`, puis `reboot`.
4. Lancez `nmcli device status`. La ligne « wifi » doit exister.

**Écran noir au démarrage**

1. Au menu de démarrage, appuyez sur `e`.
2. Ajoutez `nomodeset` à la ligne qui commence par `linux`.
3. Appuyez sur Ctrl + X.

**L'iMac ne voit pas la clé USB**

1. Écrivez à nouveau la clé avec Etcher.
2. Essayez un autre port USB.
3. Essayez une autre clé.

**C'est lent**

C'est normal pour le premier OCR. Le disque est lent. Attendez quelques minutes.

**Plus de place ou de mémoire**

Lancez `free -h` et `docker stats --no-stream`. Gardez 1 document à la fois.

## H. Mémoire utilisée attendue

| Service | Limite | Usage typique |
|---|---|---|
| Paperless-ngx | 1 400 Mo | 600 à 1 000 Mo |
| Hub | 256 Mo | 100 Mo |
| Radicale | 96 Mo | 30 Mo |
| redis | 96 Mo | 20 Mo |
| ntfy | 96 Mo | 30 Mo |
| Caddy | 96 Mo | 40 Mo |
| **Total conteneurs** | 2 040 Mo | **1 000 à 1 300 Mo** |
| Debian + Docker + Tailscale | | 400 Mo |
| Écran (Xorg + Chromium) | | 500 à 700 Mo |

L'objectif est 2,5 Go au plus. Sur 8 Go, il reste une grande marge.

## I. Connecter les téléphones à Radicale

Adresse : `https://<nom Tailscale>:5233/`. Compte : celui de la personne (voir `mots-de-passe.txt`).
Les agendas partagés sont dans l'espace « famille » : Tâches, Courses, Rappels, Agenda famille.
Le certificat de Caddy doit être installé sur le téléphone (voir `docs/04-INSTALLATION.md`).

**iPhone**

1. Réglages → Calendrier → Comptes → Ajouter un compte → Autre.
2. Choisissez « Ajouter un compte CalDAV ».
3. Serveur : `<nom Tailscale>:5233`. Entrez l'utilisateur et le mot de passe.
4. Appuyez sur Suivant. Activez Calendrier et Rappels.

**Android**

1. Installez DAVx5. Ajoutez un compte avec l'URL de base et vos identifiants.
2. Cochez les agendas et les listes de tâches à synchroniser.
3. Installez Tasks.org. Choisissez la synchronisation DAVx5.
