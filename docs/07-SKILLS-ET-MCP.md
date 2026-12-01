# 07 - Skills et serveurs MCP

Ce document explique comment utiliser Claude Code ou Claude Desktop comme "gros cerveau" de SecondBrain.

## 1. Règle de sensibilité (à lire d'abord)

- Les données **sensibles** sont : santé, impôts, banque, identité, enfants mineurs, mots de passe.
- Un modèle **cloud** (Claude) ne lit jamais leur contenu. Il voit seulement les métadonnées (titre, date, tags).
- Le contenu sensible est traité par **Ollama en local** (le Hub le fait seul).
- Les skills refusent de lire un document marqué `sensible` si le modèle est cloud.
- Les brouillons ne sont jamais envoyés. Aucun paiement n'est fait. Toute action irréversible demande ton accord.
- Ne colle jamais un mot de passe ou un jeton dans une conversation.

## 2. Les skills (dans `.claude/skills/`)

| Skill | Ce qu'elle fait | Phrases à dire |
|---|---|---|
| `sb-trier-mails` | Trie les 3 boîtes, propose des réponses en brouillon, crée les tâches, envoie les pièces jointes admin vers Paperless | "Trie mes mails." "Prépare une réponse au mail de la crèche." |
| `sb-classer-documents` | Classe un document dans l'arbre de tags, trouve les dates d'expiration, crée des rappels 60/30/7 jours, marque `sensible` | "Classe ce document." "Quels papiers expirent bientôt ?" |
| `sb-courses-achats` | Liste de courses par rayon, liens de recherche, comparaisons. N'achète rien | "Ajoute du lait aux courses." "Compare ces deux aspirateurs." |
| `sb-voyage` | Check-list de voyage, dossier de réservations, rappels, liens pré-remplis. Ne réserve pas | "On part à Lisbonne du 5 au 12 avril." |
| `sb-maison-entretien` | Calendrier d'entretien, garanties, liens avec les factures | "Qu'est-ce qui est dû pour la maison ?" "La chaudière est faite." |
| `sb-revue-hebdo` | Revue du dimanche : fait, en retard, 7 jours à venir, documents, 3 priorités, notif ntfy | "Fais la revue de la semaine." |
| `sb-consigne` | Transforme une phrase libre en appel API (essai, puis confirmation) | "Rappelle-moi jeudi d'appeler le plombier." |
| `sb-francais-simple` | Règles de français simple pour tous les textes de la famille | (s'applique seule) |

Pour l'anglais, la skill `asd-ste100` est déjà installée.

## 3. Installer les serveurs MCP

1. Copie le modèle : `cp .mcp.json.example .mcp.json`.
2. Mets les variables dans ton shell ou dans un fichier `.env` **hors du dépôt** (ex. `SB_NEXTCLOUD_PASSWORD`). Ne mets jamais de vrai secret dans `.mcp.json` si tu le versionnes.
3. Utilise des mots de passe d'application (Nextcloud, Gmail, Hotmail). Pas ton mot de passe principal.
4. Ajoute `.mcp.json` à `.gitignore`.
5. Lance Claude Code dans le dépôt. Accepte les serveurs quand il le demande.
6. Teste chaque serveur avec une action de lecture (ex. "liste mes agendas").

JSON n'accepte pas les commentaires. Voici le rôle de chaque entrée :

| Entrée | Rôle | Remarque |
|---|---|---|
| `sb-mail` | IMAP/SMTP, lecture et brouillons | Un compte par entrée. Duplique l'entrée pour Gmail, Hotmail (change le nom du compte). Utilise seulement lecture + brouillon. N'utilise pas l'outil d'envoi. |
| `sb-caldav` | Agenda et tâches Nextcloud (CalDAV) | URL : `https://<nextcloud>/remote.php/dav` |
| `sb-paperless` | Documents Paperless-ngx | Jeton API créé dans Paperless |
| `sb-ntfy` | Notifications (optionnel) | Utile pour la revue hebdo |
| `graphify` | Graphe de connaissances, installé en local (`graphify-mcp`) | Aucune variable |

Le Hub (`/api`, jeton Bearer) reste la voie principale pour les tâches, les courses, la maison et les voyages. Les MCP servent surtout au courrier, à CalDAV et à Paperless.

### Vérification des paquets (faite le 2026-12-01)

| Paquet | Résultat |
|---|---|
| `mcp-email-server` (PyPI, Wh1isper) | Vérifié : version 1.17.0 sur PyPI. `uvx` présent. Non testé avec de vrais comptes. |
| `caldav-mcp` (npm) | Vérifié : version 0.15.0. Attention : le dépôt npm est `langmail/caldav-mcp`. Le nom `@dominik1001/caldav-mcp` n'existe pas sur npm. Relis le code avant usage. |
| `@baruchiro/paperless-mcp` (npm) | Vérifié : version 2.3.1. Les noms de variables d'environnement sont à confirmer dans son README. |
| `ntfy-mcp-server` (npm) | Vérifié : version 2.4.3. Variables à confirmer dans son README. |
| `graphify-mcp` | Présent en local (`~/.local/bin/graphify-mcp`). Pas sur npm. |

Les noms de variables d'environnement des serveurs ne sont **pas** vérifiés. Lis le README de chaque paquet avant le premier lancement.

## 4. Alternative : connecteurs Claude.ai

Claude.ai propose déjà des connecteurs : **Gmail**, **Google Drive**, **Microsoft 365** (Outlook, SharePoint), **Dropbox**. On les active dans Claude.ai (Réglages, Connecteurs).

- Avantage : rien à installer, connexion sécurisée par OAuth.
- Limite : pas d'accès à Nextcloud, Paperless ni Hub.
- Les mêmes règles s'appliquent : brouillons seulement, rien de sensible lu par le cloud.
- Pour les mails Gmail ou Hotmail, le connecteur peut remplacer `sb-mail`. Pour la boîte pro univ-reims, utilise IMAP si Microsoft 365 n'est pas connecté.
