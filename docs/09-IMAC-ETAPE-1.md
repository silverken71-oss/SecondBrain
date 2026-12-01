# Étape 1 : l'iMac, écran de la famille et coffre de sauvegarde

Ce guide installe Debian 13 sur l'iMac 21,5" de 2013.
L'iMac ne héberge plus le Hub. Il a deux rôles :

- **Écran de la famille** : il affiche le Hub qui tourne sur le serveur en ligne.
- **Coffre de sauvegarde** : il reçoit chaque nuit une copie chiffrée, par Tailscale.

L'iMac a besoin du Wi-Fi seulement. Le disque lent suffit pour ces deux rôles.

## A. Avant de commencer

**Attention : macOS et toutes les données de l'iMac seront effacés.**

- [ ] Une clé USB de 4 Go ou plus. Elle sera effacée.
- [ ] Un autre ordinateur avec Internet.
- [ ] Un téléphone Android et son câble USB.
- [ ] Le nom et le mot de passe du Wi-Fi de la maison.
- [ ] Un clavier et une souris pour l'iMac.
- [ ] Un compte Tailscale, le même que celui du serveur en ligne.
- [ ] Environ 1 h de temps.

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
6. Choisissez le clavier « Français ».
7. Choisissez l'interface réseau `usb0` ou `enx…`. Pas l'interface Wi-Fi.
8. Si on demande un réseau Wi-Fi, choisissez « Ne pas configurer maintenant ».
9. Nom de machine : écrivez `imac-ecran`.
10. Domaine : laissez vide.
11. Choisissez un mot de passe pour « root ». Notez-le.
12. Créez votre utilisateur normal et son mot de passe. Notez-les.
13. Partitionnement : « Assisté - utiliser un disque entier ».
14. Choisissez le disque de l'iMac.
15. Choisissez « Tout dans une seule partition ».
16. Choisissez « Terminer le partitionnement » puis « Oui ».
17. Miroir : pays « France », miroir `deb.debian.org`. Proxy : vide.
18. Étude de popularité : répondez « Non ».
19. Choix des logiciels. Cochez avec la barre Espace :
    - [x] serveur SSH
    - [x] utilitaires usuels du système
    - [ ] Décochez tout le reste, surtout les environnements de bureau.
20. GRUB : répondez « Oui » pour l'installer sur le disque principal.
21. Retirez la clé USB quand on vous le demande. Choisissez « Continuer ».
22. L'iMac redémarre. **Laissez le téléphone branché.**

## E. Après l'installation : lancer les scripts

Il n'y a pas de Wi-Fi au début. Le téléphone donne Internet.
Les scripts peuvent être relancés sans risque.

1. Connectez-vous avec « root » et son mot de passe.
2. Vérifiez Internet : `ping -c 2 deb.debian.org`.
3. Installez git : `apt-get update && apt-get install -y git`.
4. Téléchargez SecondBrain : `git clone <URL_DU_DEPOT> /opt/SecondBrain`.
5. Entrez dans le dossier : `cd /opt/SecondBrain/infra/imac/scripts`.
6. Lancez : `./01-apres-installation.sh`. Attendez 10 à 20 minutes.
7. Le script affiche un lien Tailscale. Ouvrez-le sur un autre appareil. Connectez-vous.
8. Redémarrez : `reboot`. Reconnectez-vous en root.
9. Revenez dans le dossier : `cd /opt/SecondBrain/infra/imac/scripts`.
10. Lancez : `./02-wifi.sh`. Donnez le nom et le mot de passe du Wi-Fi.
11. Débranchez le téléphone.
12. Vérifiez Internet : `ping -c 2 deb.debian.org`.
13. Lancez : `./04-coffre-sauvegarde.sh`.
14. Le script affiche un mot de passe **une seule fois**. Copiez-le dans votre gestionnaire.
15. Notez aussi l'adresse `rest:http://serveur:…@100.x.x.x:8000/serveur`. Le serveur en ligne en a besoin.
16. Passez à l'étape serveur en ligne : `docs/10-SERVEUR-EN-LIGNE.md`.
17. Quand le serveur en ligne est prêt, revenez ici. Gardez l'adresse du serveur et le jeton du kiosque.
18. Lancez : `./03-ecran-kiosque.sh`. Donnez l'adresse `https://secondbrain.<réseau>.ts.net` et le jeton.
19. Redémarrez : `reboot`. L'écran affiche le Hub.

Le script 03 est à faire après l'étape serveur en ligne.
Le coffre (script 04) se fait avant : le serveur en ligne en a besoin pour sa première sauvegarde.

## F. Vérifier

- [ ] Après le redémarrage, le Wi-Fi se reconnecte seul : `nmcli device status`.
- [ ] `tailscale status` montre `imac-ecran` et le serveur en ligne.
- [ ] Le coffre tourne : `systemctl status coffre-restic`.
- [ ] Le coffre écoute sur l'adresse Tailscale : `ss -ltn | grep 8000`.
- [ ] L'écran de l'iMac affiche le tableau de bord.
- [ ] L'écran s'éteint après 5 minutes sans toucher.
- [ ] L'écran se rallume en bougeant la souris.
- [ ] Le lendemain d'une première sauvegarde : `ls /srv/coffre/serveur` montre `config` et `snapshots`.
- [ ] Mémoire sous 1,5 Go : `free -h`.

## G. Entretien mensuel

Une fois par mois, lancez le nettoyage. Faites-le de jour, pas pendant la sauvegarde de la nuit.

1. Connectez-vous en root sur l'iMac (SSH par Tailscale ou clavier).
2. Entrez dans le dossier : `cd /opt/SecondBrain/infra/imac/scripts`.
3. Lancez : `./05-entretien-mensuel.sh`.
4. Tapez le mot de passe du dépôt restic. Ce n'est pas celui du coffre.
5. Attendez la fin. Le disque est lent : cela peut durer une heure.
6. Vérifiez que le script finit par « Dépôt sain ».

Ce script garde 7 jours, 4 semaines et 12 mois. Lui seul efface les anciennes sauvegardes.
Le serveur en ligne ne peut rien effacer : le coffre est en « ajout seul ».

## H. Problèmes fréquents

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

**L'écran affiche une page d'erreur**

1. Vérifiez le serveur en ligne : `curl -I https://<adresse du serveur>/api/health`.
2. Vérifiez Tailscale : `tailscale status`.
3. Relancez l'écran : `systemctl restart getty@tty1`.
4. Si le serveur est coupé, l'écran montre les dernières données gardées. Il faut qu'il ait déjà affiché le Hub une fois.

**Le coffre ne démarre pas**

1. Lisez le journal : `journalctl -u coffre-restic -n 30`.
2. Vérifiez Tailscale : `tailscale ip -4`.
3. Relancez : `./04-coffre-sauvegarde.sh`.

**Mot de passe du coffre perdu**

1. Lancez : `./04-coffre-sauvegarde.sh --regenerer`.
2. Donnez le nouveau mot de passe au serveur en ligne.

## I. Mémoire attendue

| Élément | Usage typique |
|---|---|
| Debian + Tailscale | 250 Mo |
| Coffre (rest-server) | 30 Mo |
| Écran (Xorg + Chromium) | 500 à 700 Mo |
| **Total** | **moins de 1,5 Go** |

Sur 8 Go, il reste une très grande marge.
