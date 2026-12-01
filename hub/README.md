# SecondBrain Hub (backend)

FastAPI + SQLite. API sous `/api`, PWA statique servie depuis `hub/web` si le dossier existe.

## Lancer en démo (aucun compte requis)

```bash
cd hub && uv venv && uv pip install -e '.[dev]'
SB_DEMO=1 .venv/bin/uvicorn app.main:app --port 8080
curl -H 'Authorization: Bearer demo' localhost:8080/api/today
```

## Tests

```bash
cd hub && .venv/bin/pytest -q
```

## Configuration

Toutes les variables sont décrites dans `.env.example` (`SB_DEMO`, `SB_USERS`, `SB_NEXTCLOUD_*`,
`SB_PAPERLESS_*`, `SB_MAIL_ACCOUNTS`, `SB_ICS_URLS`, `SB_NTFY_*`, `SB_OLLAMA_*`, `ANTHROPIC_API_KEY`,
`SB_CLAUDE_MODEL`, `SB_SCHEDULER`, `SB_DATA_DIR`).

## Structure

- `app/main.py` : routes REST, en-têtes de sécurité, fichiers statiques.
- `app/connectors/` : interfaces + CalDAV, ICS, Paperless, IMAP, ntfy, démo.
- `app/ai/router.py` : routeur IA hybride (sensibilité, fournisseur, journal sans contenu).
- `app/commands/parser.py` : analyseur de consignes en français (règles, hors ligne).
- `app/scheduler.py` : résumé 07:00 et vérifications quotidiennes (désactivable : `SB_SCHEDULER=0`).

## Garanties

- Aucun envoi de mail : seuls des brouillons sont enregistrés (IMAP APPEND, drapeau `\Draft`).
- Données sensibles : jamais envoyées à Claude ; Ollama local ou modèle de texte fixe.
- `/api/today` n'échoue jamais à cause d'un connecteur : `warnings[]` explique.

## Docker

```bash
docker build -t secondbrain-hub .   # contexte : dossier hub/ (nécessite hub/web)
docker run --env-file .env -p 8080:8080 -v hub-data:/data secondbrain-hub
```
