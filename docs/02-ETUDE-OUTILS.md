# Étude des outils existants

Question : un outil existant fait-il déjà tout ? **Non.** Plusieurs outils libres font chacun une partie, très bien.
Décision : **assembler** ces outils et créer seulement le Hub (écran unique + consignes + IA hybride).

> Note : chiffres (étoiles, activité) issus d'une recherche du 2026-12-01, à revérifier avant installation.

## 1. Documents (OCR, classement)

| Outil | Licence | Points forts | Limites | Choix |
|---|---|---|---|---|
| **Paperless-ngx** | GPL-3.0 | OCR français, classement auto qui apprend, import depuis les mails, API, multi-utilisateur, très actif | Appli mobile tierce | ✅ **Retenu** |
| paperless-gpt / paperless-ai | MIT | Titres et tags par IA (Ollama possible) | Pas d'authentification propre | Option plus tard |
| Docspell | AGPL | Bon classifieur | Lourd (Java), communauté plus petite | ❌ |
| Papra | AGPL | Léger, joli | Jeune | ❌ |
| Digiposte (La Poste) | Commercial | Fiches de paie, admin. française | Pas d'API | Téléchargement manuel → Paperless |

## 2. Fichiers, agenda, tâches, partage famille

| Outil | Points forts | Choix |
|---|---|---|
| **Nextcloud** | Fichiers + agenda + tâches + contacts, applis iOS/Android, groupes famille, CalDAV standard | ✅ **Retenu** (votre choix) |
| Vikunja | Tâches avancées | ❌ doublon de Nextcloud Tasks |
| Grocy / Mealie / KitchenOwl | Stocks, recettes, courses | ❌ trop spécialisés au début. Mealie possible plus tard pour les menus |
| Homebox | Inventaire maison, garanties | ❌ intégré au Hub (plus simple) |
| Donetick | Corvées familiales ludiques | Option pour les enfants plus tard |

## 3. Assistant IA

| Outil | Points forts | Limites | Choix |
|---|---|---|---|
| **Claude Code / Desktop + MCP + skills** | Meilleure qualité, agit sur les outils, inclus dans l'abonnement | Cloud → interdit pour données sensibles | ✅ « gros cerveau » |
| **Ollama** | IA 100 % locale, gratuite | Besoin de 16 Go de RAM, qualité moindre | ✅ données sensibles |
| Khoj, AnythingLLM, Open WebUI | Discuter avec ses fichiers | Peu d'actions, doublon | ❌ (Open WebUI possible plus tard) |
| n8n | Automatisations | Inutile au départ : le Hub a son planificateur | ❌ |

## 4. Voix

| Option | Coût | Choix |
|---|---|---|
| **Dictée du navigateur / du clavier** dans la PWA | 0 € | ✅ étape 1 |
| Home Assistant Assist (Whisper + Piper local) | 0 € | Étape 3 (mains libres, enceinte) |

## 5. Notes / base de connaissances

Obsidian, Logseq, Anytype, AFFiNE : bons outils mais un outil de plus à apprendre. Les **Notes Nextcloud** (Markdown) suffisent au début. Obsidian peut lire le même dossier plus tard.

## 6. Applications commerciales (inspiration)

Cozi, OurHome, Notion « Life OS » : on retient **un agenda familial partagé**, **une boîte unique pour les papiers**, **des corvées récurrentes avec rappel**, **un dossier par voyage**. Ces idées sont dans le Hub.

## 7. Connexion des mails et de l'agenda pro

| Source | Méthode | Difficulté |
|---|---|---|
| @univ-reims.fr | IMAP 993 / Zimbra (à confirmer avec la DSI) | Mot de passe d'application ou SSO possible |
| Gmail | IMAP + mot de passe d'application (2FA obligatoire) | Facile |
| Hotmail | IMAP **OAuth2** obligatoire (Microsoft a coupé les mots de passe simples) | Moyenne : enregistrer une appli Azure gratuite |
| MadeForMed | Logiciel d'agenda médical, **aucune API publique trouvée** | Demander un lien **ICS**. Sinon saisie manuelle ou mail de notification |

## 8. Dépôts demandés — ce qui est utilisé

| Dépôt | Utilisation dans ce projet |
|---|---|
| Graphify-Labs/graphify | Installé (`uv tool install graphifyy`). Graphe du code dans `graphify-out/` pour éviter de relire tous les fichiers. Pour les documents familiaux : backend **Ollama** obligatoire (confidentialité). |
| affaan-m/ECC | **Pas installé en entier** (115 Mo, beaucoup de hooks). 4 skills copiés : `security-scan`, `email-ops`, `knowledge-ops`, `frontend-a11y` (licence MIT dans `third_party_licenses/`). |
| VoltAgent/awesome-claude-design | Format `DESIGN.md` repris. Style propre au projet (pas de copie de marque). Le site getdesign.md était bloqué par le réseau de la session. |
| danyuchn/asd-ste100-skill | Installé dans `.claude/skills/asd-ste100` (anglais uniquement). Adaptation française : skill `sb-francais-simple`. |
| quemsah/awesome-claude-plugins | Liste consultée. Aucun plugin mail/agenda/OCR/voix dans le top 100. Pistes notées : `anthropics/skills` (pdf, docx), `obsidianmd/obsidian-skills`, `tobi/qmd`. |
