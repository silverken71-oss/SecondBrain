# 10 - Installation en 15 minutes, sans terminal

But : mettre SecondBrain sur un serveur gratuit d'Oracle Cloud. Vous ne tapez aucune commande.
Seuls vos appareils (réseau privé Tailscale) peuvent voir le serveur.

Les libellés Oracle et Tailscale peuvent varier légèrement. Cherchez le mot le plus proche.

Il vous faut : une carte bancaire (simple vérification Oracle), un téléphone, un ordinateur, un stylo et du papier.

## A. Tailscale (le réseau privé)

1. Sur l'ordinateur, ouvrez https://login.tailscale.com et créez un compte. Vous arrivez sur la console (page « Machines »).
2. Menu du haut : cliquez sur **DNS**.
3. Section « MagicDNS » : si le bouton **Enable MagicDNS** est visible, cliquez dessus. Vous voyez « MagicDNS enabled ».
4. En bas de la page DNS, section « HTTPS Certificates » : cliquez sur **Enable HTTPS**. Confirmez. Vous voyez « HTTPS enabled ».
5. Sur cette même page DNS, en haut, repérez le nom de votre réseau : il finit par `.ts.net` (exemple : `tail1a2b3.ts.net`). Notez-le sur papier.
6. Menu du haut : **Settings**, puis dans la colonne de gauche **Keys**.
7. Cliquez sur **Generate auth key…**.
8. Laissez « Reusable » décoché. Mettez « Expiration » à **1 day**. Cliquez sur **Generate key**.
9. Cliquez sur l'icône de copie à côté de la clé (elle commence par `tskey-auth-`). Gardez cet onglet ouvert : vous allez la coller à l'étape B.
10. Sur le téléphone : installez l'appli **Tailscale** (App Store ou Play Store), ouvrez-la et connectez-vous avec le même compte. Vous voyez « Connected ».

## B. Oracle Cloud (le serveur)

1. Créez un compte sur https://www.oracle.com/fr/cloud/free (« Start for free »). Choisissez une région en France ou en Europe. La région ne se change plus ensuite.
2. Connectez-vous à la console Oracle. Menu en haut à gauche (trois barres) : **Compute**, puis **Instances**.
3. Cliquez sur **Create instance**.
4. Champ « Name » : tapez `secondbrain`.
5. Section « Image and shape », bouton **Edit** puis **Change image** : choisissez **Canonical Ubuntu**, version **24.04**. Cliquez sur **Select image**.
6. Même section, **Change shape** : choisissez « Ampere », cochez **VM.Standard.A1.Flex**. Mettez **4** OCPU et **24** Go de mémoire. Cliquez sur **Select shape**.
7. Section « Networking » : ne changez rien. « Assign a public IPv4 address » doit rester sur oui.
8. Section « Add SSH keys » : choisissez **Generate a key pair for me**. Cliquez sur **Save private key** et gardez le fichier (clé de secours, ne l'envoyez à personne).
9. Section « Boot volume » : cochez **Specify a custom boot volume size** et tapez **200** (Go).
10. En bas, cliquez sur **Show advanced options**. Onglet **Management**.
11. Dans « Initialization script », choisissez **Paste cloud-init script**.
12. Dans un nouvel onglet, ouvrez https://raw.githubusercontent.com/silverken71-oss/SecondBrain/claude/secondbrain-mvp/infra/cloud/oracle-init.sh puis sélectionnez tout le texte (Ctrl+A) et copiez (Ctrl+C).
13. Collez-le dans la zone « Initialization script » (Ctrl+V).
14. Repérez la ligne qui commence par `TS_AUTHKEY=` (en haut du texte collé) et remplacez `COLLEZ_ICI_VOTRE_CLE_TAILSCALE` par la clé copiée à l'étape A9. Gardez les deux apostrophes autour. La ligne ressemble à `TS_AUTHKEY='tskey-auth-...'`.
15. Cliquez sur **Create** (en bas). Vous voyez l'instance en « Provisioning » (orange), puis « Running » (vert).

Si Oracle affiche « Out of capacity for shape VM.Standard.A1.Flex » : réessayez dans quelques heures (tôt le matin ou le week-end), ou changez de « Availability domain » dans la section « Placement » (juste au-dessus de « Image and shape »).

## C. Attendre, puis ouvrir la page d'installation

1. Attendez 15 à 20 minutes. Le serveur s'installe seul.
2. Sur le téléphone, vérifiez que Tailscale est « Connected ».
3. Dans le navigateur du téléphone, tapez `https://secondbrain.VOTRE-RESEAU.ts.net:8446` (remplacez par le nom noté en A5).
4. Vous voyez soit « Installation en cours » (patientez, la page se met à jour), soit la page « Installer SecondBrain ».
5. Si la page ne s'ouvre pas : voir la partie G.

## D. La page « Installer SecondBrain »

1. Lisez la phrase proposée (6 mots). Vous pouvez cliquer sur **Utiliser cette idée**, ou écrire la vôtre (20 caractères ou 5 mots minimum).
2. **Écrivez la phrase sur papier maintenant.** Sans elle, personne ne peut rouvrir vos documents. Personne ne peut la retrouver.
3. Tapez la phrase dans les deux champs si vous avez choisi la vôtre.
4. Cochez **J'ai écrit ma phrase sur papier**.
5. Tapez les prénoms : 1 ou 2 adultes, et jusqu'à 3 enfants (un seul mot par prénom).
6. Cliquez sur **Installer**. Vous voyez « Installation en cours » avec l'étape du moment.
7. Attendez 10 à 20 minutes. Ne fermez pas le serveur. Vous pouvez fermer la page et revenir.

## E. La fiche de secours

1. À la fin, la page « Fiche de secours » s'affiche toute seule sur l'appareil qui a lancé l'installation. Les autres appareils ne la voient pas.
2. Cliquez sur **Imprimer**, ou recopiez sur papier : le mot de passe des sauvegardes et les liens personnels.
3. Chaque personne a son lien. Sur le téléphone de chaque personne : ouvrez son lien (bouton **Ouvrir sur ce téléphone** si c'est le sien).
4. Le lien « Écran de l'iMac » sert à l'iMac de la famille.
5. Cochez **J'ai tout noté** et cliquez sur **J'ai tout noté, terminer**. La page ne s'affichera plus jamais. Le serveur ne garde que des empreintes des liens.
6. Rangez la feuille avec la phrase secrète dans un lieu sûr. Ne la photographiez pas.
7. Vous voyez ensuite la page « SecondBrain fonctionne » avec la liste des services et l'espace disque. Le modèle d'IA finit de se télécharger encore quelques minutes.

## F. Après un redémarrage du serveur

Le coffre se referme à chaque redémarrage. C'est voulu : un voleur de disque ne lit rien.

1. Ouvrez la même adresse : `https://secondbrain.VOTRE-RESEAU.ts.net:8446`.
2. Vous voyez « Déverrouiller le coffre ». Tapez la phrase secrète. Cliquez sur **Déverrouiller**.
3. Attendez 2 à 5 minutes. La page « SecondBrain fonctionne » revient.
4. Après 5 phrases fausses, la page se bloque 15 minutes.
5. Les mises à jour automatiques ne redémarrent jamais le serveur.

## G. Problèmes fréquents

- **La page ne s'ouvre pas.** Vérifiez : Tailscale « Connected » sur le téléphone ; 20 minutes écoulées ; nom du réseau exact ; adresse en `https://` avec `:8446`.
- **« Un problème est survenu », ou la page n'arrive jamais.** Les étapes A3 et A4 sont probablement oubliées (MagicDNS, HTTPS). Faites-les : l'installation réessaie toute seule pendant 30 minutes. Passé ce délai, voir la ligne suivante.
- **Message sur la clé Tailscale.** La clé est périmée (1 jour) ou mal collée. Créez-en une autre (A6 à A9). Dans Oracle, ouvrez l'instance, cliquez sur **More actions**, puis **Terminate** (cochez la suppression du volume de démarrage), et recommencez la partie B. Même remède si l'installation reste bloquée sur une erreur après 30 minutes.
- **L'installation des services a échoué.** Sur la page, cliquez sur **Reprendre l'installation**. Cela ne perd rien.
- **Le coffre ne s'ouvre pas.** La phrase est sensible aux majuscules et au clavier. Essayez-la lentement.
- **Phrase perdue.** Rien ne peut être récupéré. Il faut tout recommencer (partie B).
- **Aller voir ce qui s'est passé (avancé).** Le journal est `/var/log/secondbrain-init.log` ; la console Oracle (Cloud Shell, console série) ou la clé SSH de secours donnent accès au serveur.

Sécurité en deux phrases : seuls les appareils connectés à votre Tailscale ouvrent ces pages. Le disque de vos données est chiffré avec votre phrase, que le serveur ne garde jamais.

---

# Annexe : installation manuelle (avancé)

Pour les personnes à l'aise avec un terminal. Les scripts sont dans `infra/cloud/scripts/`.

**Chemin automatique (ce qu'utilise l'installation sans terminal)**
- `infra/cloud/oracle-init.sh` : texte collé dans Oracle ; clone le dépôt dans `/opt/secondbrain` et lance `00-bootstrap.sh`.
- `00-bootstrap.sh` : mises à jour automatiques, Docker et Tailscale (dépôts officiels), service `secondbrain-coffre` (page web, `127.0.0.1:8446`, publiée par `tailscale serve`). État dans `/var/lib/secondbrain/state`.
- `infra/cloud/unlock/unlock.py` : pages d'installation, de déverrouillage et d'état. Tests : `cd infra/cloud/unlock && python3 -m pytest -q`.
- Le coffre est un fichier LUKS2, `/srv/secondbrain.luks` (taille : espace libre moins 25 Go, 40 Go minimum), monté sur `/srv/secondbrain`.
- Pare-feu : les règles `iptables` d'Oracle ne sont pas modifiées (Oracle déconseille de les remplacer). Tailscale ajoute ses propres règles. Les services écoutent seulement sur `127.0.0.1`. Le port 22 reste l'accès de secours par clé SSH.

**Chemin manuel avec un disque séparé (machine déjà créée, accès SSH)**
1. `sudo apt-get install -y git`, puis cloner le dépôt et `cd infra/cloud/scripts`.
2. `sudo ./01-preparer-serveur.sh` (Docker, Tailscale, pare-feu ; ouvrir le lien Tailscale affiché).
3. `sudo ./02-volume-chiffre.sh /dev/oracleoci/oraclevdb` (disque séparé ; écrire la phrase sur papier).
4. `sudo ./03-demarrer.sh` (10 à 20 minutes). Mots de passe : `sudo cat /srv/secondbrain/config/.env`.
5. Après un redémarrage : `sudo ./deverrouiller.sh` (gère aussi le coffre en fichier).

**Sauvegardes vers l'iMac (facultatif, après l'installation)**
- `sudo ./sauvegarde.sh --installer` : demande le mot de passe de l'utilisateur `serveur` de l'iMac (voir `docs/09-IMAC-ETAPE-1.md`). Le mot de passe restic de la fiche de secours est réutilisé. Minuteur chaque nuit vers 3 h 15.
- Test : `sudo ./sauvegarde.sh`. Restauration : `infra/cloud/scripts/restaurer.md`. Dépôt en ajout seul : nettoyage mensuel à faire depuis l'iMac.
- La page d'état affiche la date de la dernière sauvegarde.

**Dépannage avancé**
- Réseau : `sudo tailscale status`, `sudo iptables -L INPUT -n --line-numbers`.
- Journaux : `sudo journalctl -u secondbrain-coffre`, `/var/log/secondbrain-setup.log`, `docker compose logs <service>`.
- Plan B hébergeur (Hetzner CAX21 arm64, environ 5 à 8 euros par mois, non vérifié) : mêmes scripts, puis `restaurer.md`.
- Limites gratuites Oracle (4 OCPU, 24 Go, 200 Go de disque) et règle de récupération des machines inactives : non vérifiées, relire les conditions d'Oracle. Le mode « Pay As You Go » sans dépasser les limites réduit ce risque.
