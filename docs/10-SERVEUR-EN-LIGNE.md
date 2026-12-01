# 10 - Serveur en ligne (Oracle Cloud, gratuit)

But : faire tourner SecondBrain sur un serveur en ligne, gardé privé par Tailscale.
Les points marqués **à vérifier** viennent de ma mémoire. Relisez-les sur le site d'Oracle.

## A. Pourquoi et schéma

- Le PC de la maison n'a plus besoin d'être allumé.
- Les documents restent chiffrés sur le disque du serveur.
- Rien n'est public : seuls vos appareils Tailscale voient le serveur.
- L'iMac garde l'écran de la famille et les sauvegardes.

```
 Téléphones / PC / iMac (Tailscale)
        │  HTTPS privé (*.ts.net)
        ▼
 Serveur Oracle (France, arm64)         iMac « imac-ecran »
  Hub 443 · Nextcloud 8443              écran famille
  Paperless 8444 · ntfy 8445     ───►   coffre restic (port 8000)
  Ollama (IA locale)             sauvegarde chaque nuit
  disque de données chiffré LUKS
```

Fichiers : `infra/cloud/` (compose, scripts, `restaurer.md`).

## B. Créer le compte Oracle

- [ ] Allez sur oracle.com/fr/cloud/free et cliquez sur « Start for free ».
- [ ] Entrez votre e-mail, votre nom et votre pays : France.
- [ ] Choisissez la **région d'origine** : France Sud (Marseille) ou France Centre (Paris).
- [ ] Attention : la région d'origine ne se change plus après la création. **À vérifier**.
- [ ] Entrez une carte bancaire. C'est une simple vérification.
- [ ] Attendez le mail d'activation. Cela peut prendre quelques heures.

Limites « Always Free » utiles ici (**à vérifier**) :
- Jusqu'à 4 OCPU et 24 Go de mémoire sur les machines Ampere A1 (arm64).
- Jusqu'à 200 Go de stockage disque au total (disque de démarrage compris).
- Si la page affiche « Out of host capacity » : réessayez plus tard.
- Essayez aussi un autre « domaine de disponibilité » dans la liste.
- Réessayer le matin tôt ou le week-end marche souvent.

Compte « Pay As You Go » (**à vérifier**) :
- [ ] Passez le compte en Pay As You Go, en restant dans les limites gratuites.
- [ ] Oracle dit que cela réduit le risque de récupération de la machine.
- [ ] Vous ne payez rien tant que vous restez dans les limites. Mettez une alerte de budget à 1 €.

## C. Créer la machine

- [ ] Console Oracle : Compute > Instances > Create instance.
- [ ] Nom : `serveur`.
- [ ] Image : Canonical Ubuntu 24.04 (version aarch64 / ARM).
- [ ] Forme : VM.Standard.A1.Flex, 4 OCPU, 24 Go de mémoire.
- [ ] Réseau : gardez l'adresse IP publique (utile seulement pour la première connexion).
- [ ] Clé SSH : « Generate a key pair » et téléchargez les deux fichiers. Gardez-les.
- [ ] Volume de démarrage : 50 Go.
- [ ] Cliquez sur « Create ».
- [ ] Menu Storage > Block volumes > Create : 150 Go, nom `donnees`.
- [ ] Ouvrez l'instance, onglet « Attached block volumes », puis « Attach block volume ».
- [ ] Type d'attachement : « Paravirtualized ». Cela évite des commandes iSCSI. **À vérifier**.
- [ ] Pare-feu Oracle (Security list) : ne rajoutez **aucune** règle d'entrée.
- [ ] Tailscale marche sans port ouvert, car il part du serveur vers l'extérieur.
- [ ] Oracle chiffre déjà les volumes au repos. C'est une couche en plus, pas la protection principale.
- [ ] La vraie protection est le chiffrement LUKS, dont vous seuls avez la phrase.

## D. Installer

Connectez-vous : `ssh -i cle.key ubuntu@<adresse-ip-publique>`.

- [ ] `sudo apt-get install -y git`
- [ ] `git clone <adresse-de-votre-depot> SecondBrain`
- [ ] `cd SecondBrain/infra/cloud/scripts`
- [ ] Étape 1 : `sudo ./01-preparer-serveur.sh`
- [ ] Ouvrez le lien Tailscale affiché et connectez-vous avec votre compte.
- [ ] Console Tailscale > DNS : activez « MagicDNS » et « HTTPS Certificates ».
- [ ] Sur votre PC avec Tailscale : `ssh ubuntu@serveur`. Cela doit marcher.
- [ ] Alors fermez SSH sur Internet : `sudo ./01-preparer-serveur.sh --fermer-ssh`.
- [ ] Si le serveur ne répond plus via Tailscale, vérifiez les règles : voir partie I.
- [ ] Trouvez le disque : `lsblk`. Le disque de 150 Go n'a pas de point de montage.
- [ ] Étape 2 : `sudo ./02-volume-chiffre.sh /dev/oracleoci/oraclevdb`.
- [ ] Tapez `EFFACER` pour confirmer. Choisissez une longue phrase secrète.
- [ ] **Écrivez la phrase sur papier tout de suite.**
- [ ] Étape 3 : `sudo ./03-demarrer.sh`. Comptez 10 à 20 minutes.
- [ ] Les mots de passe sont dans `sudo cat /srv/secondbrain/config/.env`.
- [ ] Les services démarrent seuls. Le modèle IA `qwen2.5:3b` se télécharge.

Image arm64 : toutes les images du compose ont été vérifiées. Tika et Gotenberg marchent aussi.
L'IA tourne sur le processeur : attendez-vous à quelques secondes par réponse.

Charge normale (**à vérifier** avec Oracle, onglet Metrics) :
- Paperless, Nextcloud et les tâches planifiées font peu de calcul.
- Ollama ne calcule que quand on le sollicite.
- Un minuteur hebdomadaire fait un entretien léger (nettoyage Docker, petite question à l'IA).

Règle de récupération des machines inactives (**à vérifier**, texte exact sur le site d'Oracle) :
Oracle peut reprendre une machine gratuite si, pendant 7 jours, les trois valeurs sont basses.
- Processeur (95e centile) sous 20 %.
- Réseau sous 20 %.
- Mémoire sous 20 % (machines A1 seulement).
Ce stack peut rester sous ces seuils. D'où le conseil Pay As You Go de la partie B.

## E. Tailscale sur les téléphones et PC

- [ ] Installez l'appli Tailscale (Play Store, App Store, tailscale.com/download).
- [ ] Connectez-vous avec **le même compte** que le serveur.
- [ ] Ouvrez `https://serveur.<votre-reseau>.ts.net` (le script affiche l'adresse exacte).
- [ ] Le cadenas est vert : c'est un vrai HTTPS.
- [ ] Android (Chrome) : menu > « Installer l'application ».
- [ ] iPhone (Safari) : Partager > « Sur l'écran d'accueil ».
- [ ] Nextcloud : `https://serveur.<réseau>.ts.net:8443`. Utilisez cette adresse dans l'appli.
- [ ] Paperless : port `8444`. ntfy : port `8445`.
- [ ] Appli ntfy : adresse du serveur `https://serveur.<réseau>.ts.net:8445`.

Droits conseillés (ACL Tailscale, console > Access controls) :

```json
{
  "tagOwners": { "tag:serveur": ["autogroup:admin"] },
  "acls": [
    {"action":"accept","src":["autogroup:member"],"dst":["tag:serveur:443,8443,8444,8445"]},
    {"action":"accept","src":["imac-ecran"],"dst":["tag:serveur:443"]},
    {"action":"accept","src":["tag:serveur"],"dst":["imac-ecran:8000"]},
    {"action":"accept","src":["autogroup:admin"],"dst":["tag:serveur:22"]}
  ],
  "ssh": [
    {"action":"accept","src":["autogroup:admin"],"dst":["tag:serveur"],"users":["ubuntu"]}
  ]
}
```

Exemple à adapter : mettez l'étiquette `tag:serveur` sur la machine, et nommez vos appareils.

## F. Sauvegardes vers l'iMac et fiche de secours

L'iMac garde un serveur restic en « ajout seul » (voir `docs/09-IMAC-ETAPE-1.md`).
Le serveur peut ajouter des copies, mais jamais effacer les anciennes.

- [ ] Sur le serveur : `sudo ./sauvegarde.sh --installer`.
- [ ] Entrez le mot de passe de l'utilisateur `serveur` créé sur l'iMac.
- [ ] Le script affiche un mot de passe restic **une seule fois**. Écrivez-le sur papier.
- [ ] Tapez `OK`. Le minuteur tourne ensuite chaque nuit vers 3 h 15.
- [ ] Test : `sudo ./sauvegarde.sh`. Puis `sudo systemctl list-timers 'secondbrain-*'`.
- [ ] Une fois par mois, nettoyez les vieilles copies **depuis l'iMac**
      (`restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune`, avec accès direct au dépôt).
- [ ] Option : deuxième copie sur un Hetzner Storage Box ou un disque USB (à décrire plus tard).
- [ ] Une fois par trimestre, essayez une restauration : `infra/cloud/scripts/restaurer.md`.

**Fiche de secours** (papier, dans un lieu sûr) :
- [ ] La phrase secrète du disque LUKS.
- [ ] Le mot de passe restic.
- [ ] Le compte Tailscale (e-mail et mot de passe, ou méthode de connexion).
- [ ] Le compte Oracle (e-mail et mot de passe).
- [ ] Le mot de passe du serveur de sauvegarde de l'iMac.
- [ ] Ne photographiez pas cette fiche. Ne l'envoyez par aucun message.

## G. Après un redémarrage

Le disque reste fermé après un redémarrage. C'est voulu : un voleur de disque ne lit rien.
Les redémarrages sont rares (panne, maintenance Oracle). L'écran de l'iMac affiche « hors ligne » entre-temps.

- [ ] Un adulte se connecte : `ssh ubuntu@serveur` (Tailscale).
- [ ] `cd SecondBrain/infra/cloud && sudo ./deverrouiller.sh`.
- [ ] Tapez la phrase secrète.
- [ ] Attendez 2 à 5 minutes. L'écran de l'iMac revient tout seul.
- [ ] Les mises à jour automatiques ne redémarrent jamais le serveur. Redémarrez-le à la main, un jour choisi.

## H. Plan de secours : Hetzner

Si Oracle reprend ou bloque la machine. Prix : environ 5 à 8 € par mois, **à vérifier**.

- [ ] Créez un compte sur hetzner.com/cloud.
- [ ] Nouveau serveur : CAX21 (arm64) ou CX32 (x86), lieu en Europe, Ubuntu 24.04.
- [ ] Ajoutez un volume (Volumes) de la taille voulue, sans formatage automatique.
- [ ] Ajoutez votre clé SSH.
- [ ] Suivez la partie D. Les fichiers sont identiques (les images ont une version x86 et arm64).
- [ ] Pour le disque, utilisez `/dev/disk/by-id/scsi-0HC_Volume_<numéro>`.
- [ ] Puis restaurez vos données : `infra/cloud/scripts/restaurer.md`.

## I. Problèmes fréquents

- **« Out of host capacity »** : réessayez, ou changez de domaine de disponibilité.
- **Le serveur ne répond plus via Tailscale** : connectez-vous à la console Oracle (Cloud Shell, ou console série).
  Lancez `sudo tailscale status`, puis `sudo ufw status`. Si besoin : `sudo ufw allow in on tailscale0`.
  Sur Ubuntu d'Oracle, d'anciennes règles `iptables` peuvent gêner : `sudo iptables -L INPUT -n --line-numbers` (**à vérifier**).
- **`tailscale serve` échoue** : activez « HTTPS Certificates » dans la console Tailscale, onglet DNS. Relancez `03-demarrer.sh`.
- **Le disque ne s'ouvre pas** : la phrase est sensible aux majuscules. Vérifiez le clavier (QWERTY ou AZERTY).
- **Le disque est introuvable** : vérifiez qu'il est « Attached » dans Oracle, puis `lsblk`.
- **Nextcloud dit « domaine non approuvé »** : `TS_HOST` du `.env` doit valoir le nom `.ts.net` exact. Relancez `03-demarrer.sh`.
- **Sauvegarde en échec** : l'iMac est-il allumé et sur Tailscale ? Test : `curl http://imac-ecran:8000/`.
- **Voir les journaux** : `sudo journalctl -u secondbrain-sauvegarde` et `docker compose logs <service>`.
- **L'IA est lente** : normal sur processeur. Gardez un petit modèle (`OLLAMA_MODEL` dans `.env`).
