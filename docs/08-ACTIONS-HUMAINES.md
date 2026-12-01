# Ce que Claude ne peut pas faire seul

Ces actions demandent **vous**. Raison : mot de passe, matériel, ou décision personnelle.

## À faire une fois (ordre conseillé)

| # | Action | Pourquoi je ne peux pas | Temps |
|---|---|---|---|
| 1 | Choisir le PC de la maison (8 Go RAM minimum, 16 Go pour l'IA locale) et un disque externe pour les sauvegardes | Matériel physique | — |
| 2 | Installer Linux + Docker, puis suivre `docs/04-INSTALLATION.md` | Je n'ai pas accès à votre PC | 1 h |
| 3 | Créer un compte Tailscale gratuit. L'installer sur le PC et les 2 téléphones | Compte personnel | 15 min |
| 4 | Gmail : activer la validation en 2 étapes, créer un **mot de passe d'application** | Connexion à votre compte Google | 5 min |
| 5 | univ-reims.fr : demander à la DSI le serveur IMAP et si un mot de passe d'application est possible | Règles de l'université | 1 mail |
| 6 | Hotmail : créer une application Azure gratuite (OAuth2). Microsoft bloque les mots de passe simples | Connexion à votre compte Microsoft | 20 min |
| 7 | MadeForMed : demander un **lien d'abonnement ICS** à l'agenda | Aucune API publique trouvée | 1 mail |
| 8 | Créer les comptes Nextcloud (vous, votre femme) et activer la double authentification | Mots de passe personnels | 10 min |
| 9 | Scanner ou photographier les papiers (identité, livret de famille, maison) et les déposer dans « À classer » | Documents physiques | progressif |
| 10 | Ajouter le champ « Expiration » dans Paperless sur passeports, cartes, assurances | Dates à vérifier par vous | progressif |
| 11 | (Option) Clé API Anthropic pour les brouillons de mails dans le Hub. Payant à l'usage. Sans clé : Claude Code / Desktop (abonnement) + IA locale | Facturation | 5 min |
| 12 | Fusionner la branche `claude/secondbrain-mvp` dans `main` sur GitHub | Votre décision | 1 min |

## Ce qui n'a pas été testé ici (pas de Docker dans la session cloud)

- Démarrage réel de la pile `docker compose` (configuration validée, images vérifiées).
- Scripts `nextcloud-init.sh` et `paperless-init.sh` (syntaxe vérifiée seulement).
- Connexions réelles IMAP / CalDAV / Paperless (testées avec des simulations).
- Dictée vocale sur iPhone (Safari) : dépend de la version d'iOS. Solution de secours : la touche micro du clavier.

## Limites connues

- Le Hub ne **réserve** et n'**achète** rien. Il prépare des liens. C'est volontaire.
- Les mails de l'université passent par Claude (niveau NORMAL) sauf si un motif sensible est trouvé. Si votre employeur l'interdit, laissez `ANTHROPIC_API_KEY` vide : l'IA locale sera utilisée.
- Paperless est figé en version 2.20 (stable, connue). La version 3.x existe : migration à prévoir plus tard.
- Le site getdesign.md (modèles DESIGN.md) était bloqué : le style du Hub est propre au projet.
