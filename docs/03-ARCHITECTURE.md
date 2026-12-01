# Architecture — SecondBrain

Principe : **assembler, pas reconstruire**. On réutilise des logiciels libres solides.
On écrit seulement la « colle » : le **Hub** (tableau de bord + consignes + IA hybride) et des **skills Claude**.

## 1. Vue d'ensemble

```
 Téléphones (Android + iPhone) / PC / écran iMac
   │  PWA Hub (hors ligne)   Appli Nextcloud   Tasks.org / Rappels iOS (CalDAV)
   ▼
 Tailscale (VPN gratuit, aucun port public, HTTPS *.ts.net via « tailscale serve »)
   ▼
 ┌──── Serveur en ligne (Oracle Cloud arm64 ; PC maison en option) ────┐
 │ Disque de données chiffré LUKS (déverrouillage manuel)              │
 │ ├─ Nextcloud  : fichiers, agenda, tâches, contacts (CalDAV/CardDAV) │
 │ ├─ Paperless-ngx (+Tika, Gotenberg) : OCR, classement, mails→PDF    │
 │ ├─ Hub (FastAPI + PWA) : écran « Aujourd'hui », consignes, IA       │
 │ ├─ ntfy : notifications push (résumé du matin, échéances)           │
 │ └─ Ollama : IA locale pour données sensibles (processeur)           │
 │ Sauvegarde : restic chiffré chaque nuit → iMac (ajout seul)         │
 └─────────────────────────────────────────────────────────────────────┘
   ▲ IMAP/SMTP : univ-reims (Zimbra), Gmail, Hotmail (OAuth2)
   ▲ ICS : agenda pro MadeForMed (si lien disponible)
   ▲ Claude Code / Claude Desktop + MCP (abonnement existant) : skills
```

### Déploiement

- **Serveur en ligne** (`infra/cloud/`, guide `docs/10-SERVEUR-EN-LIGNE.md`) : tout le stack tourne chez Oracle (repli Hetzner). Rien n'est public, seul Tailscale y accède. Les données sont sur un disque chiffré LUKS ; après un redémarrage, un adulte lance `sudo ./deverrouiller.sh`.
- **iMac** : écran familial (Hub) et **coffre de sauvegarde** (serveur restic en ajout seul). Il ne fait tourner aucun service de données.
- **Variante PC maison** (`infra/`, Caddy) : reste possible pour une installation 100 % locale.

## 2. Qui fait quoi

| Besoin | Outil | Pourquoi |
|---|---|---|
| Fichiers, partage famille, hors ligne | Nextcloud | Applis iOS/Android, partage par groupe |
| Agenda + tâches + courses + rappels | Nextcloud Calendar/Tasks (CalDAV) — ou **Radicale** sur l'iMac léger (`SB_CALDAV_URL`) | Synchro native sur les 2 téléphones |
| Documents admin (OCR, tags, échéances) | Paperless-ngx | Classement auto, recherche plein texte |
| Écran unique, voix, IA, maison, voyages | **Hub** (à créer) | Aucun outil existant ne réunit tout |
| Notifications | ntfy | Gratuit, auto-hébergé, iOS + Android |
| IA sensible | Ollama (local) | Rien ne sort de la maison |
| IA non sensible, gros travaux | Claude (Code/Desktop + skills) | Qualité, inclus dans l'abonnement |

## 3. Le Hub

- Code : `hub/app` (Python 3.12+, FastAPI, SQLite, httpx). Front : `hub/web` (HTML/CSS/JS sans build, PWA).
- Mode **démo** (`SB_DEMO=1`) : faux connecteurs en mémoire. Permet de tester sans aucun compte.
- Données propres au Hub (SQLite `SB_DATA_DIR/hub.db`) : équipements maison, entretiens, voyages, échéances, journal des consignes.
- Données externes : lues/écrites via connecteurs (CalDAV, Paperless, IMAP). Le Hub ne copie pas les mails.

### 3.1 Connecteurs (interfaces Python, `hub/app/connectors/`)

| Interface | Implémentation réelle | Démo |
|---|---|---|
| `TaskStore` : list_lists, list_tasks(list), add_task, complete_task | CalDAV (lib `caldav`) Nextcloud ; listes « Tâches », « Courses », « Rappels » | mémoire |
| `CalendarStore` : list_events(start,end) | CalDAV + ICS externes (`SB_ICS_URLS`) | mémoire |
| `DocumentStore` : search(q), recent(n), expiring(days) | Paperless REST API (token) | mémoire |
| `MailBox` (une par compte) : list_actionable(n), get(id), save_draft(id, body) | IMAP (`imaplib`, SSL) ; Hotmail : XOAUTH2 | mémoire |
| `Notifier` : send(title, body, priority) | ntfy HTTP | journal |
| `LLM` : complete(prompt, system) → str | Ollama HTTP / Anthropic API | règles fixes |

### 3.2 Routeur IA hybride (`hub/app/ai/router.py`)

1. `classify_sensitivity(text, tags)` → `SENSIBLE` ou `NORMAL`.
   SENSIBLE si : tag Paperless `sensible`, ou motifs (IBAN, n° sécu `[12]\d{12,14}`, passeport, carte d'identité, santé/médical/ordonnance, impôts/avis d'imposition, banque/relevé, mot de passe, enfant mineur).
2. SENSIBLE → `ollama` si `SB_OLLAMA_URL` défini, sinon **aucune IA** (réponse par modèle de texte fixe).
3. NORMAL → `claude` si `ANTHROPIC_API_KEY` défini, sinon `ollama`, sinon aucune IA.
4. Chaque appel est journalisé (fournisseur, niveau), **jamais** le contenu.

### 3.3 Consignes texte/voix (`hub/app/commands/parser.py`)

Analyse par règles (gratuite, hors ligne). IA seulement si aucune règle ne trouve.

| Exemple | Intention | Action |
|---|---|---|
| « Ajoute du lait et des œufs aux courses » | `courses.ajouter` | 2 articles dans la liste Courses |
| « Rappelle-moi de payer la taxe foncière le 15 octobre » | `rappel.creer` | tâche datée dans « Rappels » + alarme |
| « Rappelle-moi demain à 9h d'appeler le garage » | `rappel.creer` | idem (dates relatives : aujourd'hui, demain, après-demain, lundi…, dans N jours/semaines) |
| « Tâche : nettoyer la gouttière » / « Il faut … » | `tache.creer` | tâche dans « Tâches » |
| « Note : code portail 1234 » | `note.creer` | note (SQLite), marquée sensible si motif |
| autre | `inconnu` | proposer, ne rien faire |

Une consigne renvoie d'abord un **aperçu** (`dry_run`), puis l'utilisateur confirme. Exception : `courses.ajouter` s'exécute directement.

### 3.4 API REST (préfixe `/api`, JSON, auth par jeton)

Mails triés (décisions), factures, planning pro, conflits et mesure : contrat détaillé dans `docs/12-CONTRAT-MAILS-ADMIN.md` (routes `/api/decisions*`, `/api/bills*`, `/api/pro/*`, `/api/conflicts`, `/api/stats/mail`).

Auth : en-tête `Authorization: Bearer <jeton>`. Jetons dans `SB_USERS` (`nom:role:jeton,…`), rôles `admin`, `adulte`, `enfant` (enfant : lecture seule + courses + ses tâches), `ecran` (écran partagé de l'iMac : comme enfant, peut cocher les tâches familiales, voit le nombre de mails et les titres des papiers à renouveler, jamais leur contenu). `/api/health` est public.

| Méthode | Chemin | Rôle min | Réponse |
|---|---|---|---|
| GET | `/api/health` | — | `{status, demo, version}` |
| GET | `/api/me` | enfant | `{name, role}` |
| GET | `/api/today` | enfant | `{date, events[], tasks_due[], reminders[], shopping_count, mails_actionable, expiring_docs[], maintenance_due[]}` |
| GET | `/api/dashboard` | ecran | vue d'ensemble : `{events (7 j), tasks{late,today,week,no_date}, reminders, shopping[str], maintenance, renewals[{title,expires}], trips, mails_actionable}` — écran partagé : titres et dates seulement |
| GET | `/api/tasks?list=Tâches` | enfant | `[{id, title, due, done, list, categories[], who}]` (`who` = membre de la famille ou null, via CATEGORIES ou « (Nom) » ; événements : `who` aussi) |
| POST | `/api/tasks` `{title, due?, list?, who?}` | enfant | tâche (`who` doit être un membre, sinon 422) |
| GET | `/api/family` | enfant | `[{name, color, initial}]` (`SB_FAMILY`, aussi dans `/api/dashboard` et `/api/sync`) |
| POST | `/api/tasks/{id}/done` | enfant | tâche |
| GET | `/api/shopping` | enfant | `[{id, title, done, links[]}]` (liens de recherche marchands) |
| POST | `/api/shopping` `{items:[str]}` | enfant | liste |
| POST | `/api/shopping/{id}/done` | enfant | article coché |
| GET | `/api/calendar?days=7` | enfant | `[{id, title, start, end, calendar, location}]` |
| GET | `/api/mails` | adulte | `[{id, account, from, subject, date, snippet, needs_reply}]` |
| POST | `/api/mails/{account}/{id}/draft` `{instructions?}` | adulte | `{draft, provider, saved:true}` — brouillon enregistré dans IMAP, **jamais envoyé** |
| GET | `/api/documents?q=` | adulte | `[{id, title, tags[], created, url, sensitive}]` |
| GET | `/api/documents/expiring?days=60` | adulte | idem + `expires` |
| GET/POST | `/api/house/items` | adulte (GET: enfant) | équipements `{id, name, room, brand, purchase_date, warranty_end, notes}` |
| GET/POST | `/api/house/maintenance` | adulte | `{id, item_id?, title, every_days, last_done, next_due}` |
| POST | `/api/house/maintenance/{id}/done` | adulte | recalcule `next_due` |
| GET/POST | `/api/trips` | adulte | `{id, title, start, end, destination, bookings[], checklist[]}` |
| POST | `/api/trips/{id}/checklist` | adulte | génère la check-list type (papiers, santé, maison, valise) |
| POST | `/api/commands` `{text, dry_run=true}` | enfant | `{intent, params, preview, executed, result?}` |
| GET | `/api/sync` | enfant | instantané complet pour le cache hors ligne de la PWA |

Quotidien enfant (`ecran` et `enfant` = même droits ; membres de `/api/family` ont un `kind` adult/child : `SB_FAMILY="Léa:#8FD3FF:enfant"`, sinon rôle `enfant` de `SB_USERS`) :

| Méthode | Chemin | Rôle min | Réponse / corps |
|---|---|---|---|
| GET | `/api/childcare?days=7` | enfant | `[{date, child, place, drop_by, pick_by, drop_time, pick_time, exception, note}]` (week-ends sans garde omis) |
| GET/PUT | `/api/childcare/pattern` | adulte | PUT `{child, days:[{weekday 0-6, drop_by, pick_by, place, drop_time, pick_time}]}` remplace la semaine type |
| POST/DELETE | `/api/childcare/exception` | adulte | POST `{date, child, drop_by?, pick_by?, place?, note?}` ; DELETE `?date=&child=` |
| GET | `/api/routines` | enfant | `[{child, color, routines:[{id, name, steps:[{id,label,icon,done}], all_done}], stars_week, stars_total, goal:{target,label,progress,reached}\|null}]` |
| POST | `/api/routines/{rid}/steps/{sid}/toggle` | enfant (ecran ok) | bloc de l'enfant + `star_awarded` (1 étoile par routine et par jour) |
| PUT | `/api/routines` | adulte | `[{id?, name, child, steps:[{id?, label, icon}]}]` ; icônes : dents, habits, chaussures, petitdej, toilettes, mains, cartable, doudou, bain, pyjama, histoire, lit, ranger, manteau |
| PUT | `/api/rewards` | adulte | `{child, target (0 = supprimer), label}` |
| GET/POST | `/api/chores` | enfant / adulte | `[{id, title, who, next_due, days_left}]` ; POST `{title, every_days \| weekdays[], rotation[]}` |
| POST | `/api/chores/{id}/done` | enfant (ecran ok) | avance la rotation et `next_due` |
| DELETE | `/api/chores/{id}` | adulte | |
| GET/POST | `/api/messages` | enfant / adulte | `[{id, text ≤140, author, color, created, expires, pinned}]` ; POST `{text, pinned?, days?=3}` |
| DELETE | `/api/messages/{id}` | adulte | |

`/api/dashboard` ajoute `childcare` (aujourd'hui + demain), `routines`, `chores` (échéance ≤ 2 j), `messages` (non expirés, 3 max) et `load` (`[{name, color, tasks, chores, childcare, total}]`, adultes seulement, sur 7 jours).

Météo, menu et stocks (étape 2) :

| Méthode | Chemin | Rôle min | Réponse / corps |
|---|---|---|---|
| GET | `/api/stocks` | enfant (ecran ok) | `[{id, name, category (Bébé\|Pharmacie\|Ménager\|Épicerie), level (ok\|bas\|vide), auto_add}]`, vides puis bas en premier |
| POST | `/api/stocks` `{name, category, level?=ok, auto_add?=true}` | adulte | article + `added_to_shopping` ; 409 si le nom existe |
| POST | `/api/stocks/{id}/level` `{level}` | enfant (ecran ok) | article + `added_to_shopping` : bas/vide + `auto_add` ajoute à la liste CalDAV « Courses » si absent (sans casse ni accents) |
| DELETE | `/api/stocks/{id}` | adulte | |

`/api/dashboard` ajoute `weather` (`{now{temp,code,label,icon_key}, today{min,max,rain_max}, tomorrow{…}, advice[str], hourly_next[{hour,temp,rain}]}` ; `icon_key` : soleil, nuage, pluie, neige, orage, brouillard ; Open-Meteo, cache 30 min, règles de tenue dans `connectors/weather.py`), `menu` (`{today{d,s}, tomorrow{d,s}, link}`, titres seulement ; Table & Panier `GET {SB_TP_URL}/api/menu` + jeton Bearer `SB_TP_MENU_TOKEN`, lecture seule, cache 15 min ; `null` si non configuré) et `stocks_low` (`[{id, name, category, level, in_shopping}]`). Une panne météo ou menu donne `null` + un avertissement dans `warnings[]` (« Jeton Table & Panier invalide » sur 401). `/api/sync` ajoute `stocks`. Variables : `SB_WEATHER_LAT`, `SB_WEATHER_LON` (défaut Reims), `SB_TP_URL`, `SB_TP_MENU_TOKEN`.

Précisions d'implémentation :
- Enfant : peut cocher ses tâches et les courses ; `rappel.creer` / `note.creer` → aperçu seulement (403 à l'exécution) ; pas de mails ni documents dans `/api/today` et `/api/sync`.
- Échéance d'un document : champ personnalisé Paperless « Expiration » ou « Échéance ».
- Variables en plus : `SB_SCHEDULER` (0 = désactivé), `SB_WEB_DIR`, `SB_PAPERLESS_PUBLIC_URL` (liens vus depuis le téléphone), `SB_NTFY_TOKEN` (ntfy refuse l'anonyme).
- Sans règle reconnue, l'IA (si configurée) reformule la consigne, puis les règles l'analysent à nouveau.

Une erreur de connecteur ne casse pas `/api/today` : le bloc concerné est vide et `warnings[]` explique.

### 3.5 Tâches planifiées (dans le Hub, APScheduler ou boucle asyncio)

- 07:00 : résumé du jour → ntfy.
- Chaque jour : échéances documents (60/30/7 jours), entretiens maison dus → ntfy + tâche « Rappels ».

## 4. Sécurité

Voir `docs/06-SECURITE.md`. Résumé : VPN Tailscale, aucun port ouvert, secrets dans `.env`, brouillons jamais envoyés, IA externe interdite sur données sensibles, sauvegarde chiffrée 3-2-1, comptes séparés.

## 5. Étapes de livraison

1. **MVP** (ce dépôt) : infra compose + Hub (démo + connecteurs) + skills + guides.
2. Connexion réelle des comptes (action humaine : mots de passe d'application, OAuth Hotmail, lien ICS MadeForMed).
3. Option voix mains libres : Home Assistant Assist (Whisper/Piper local).
4. Comptes enfants.
