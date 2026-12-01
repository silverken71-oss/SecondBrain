# CLAUDE.md — SecondBrain

Assistant de vie familial auto-hébergé (Nextcloud + Paperless-ngx + Hub FastAPI/PWA + skills Claude).

## Lire en premier (économie de tokens)
- `docs/03-ARCHITECTURE.md` : contrat (connecteurs, API, routeur IA, consignes). Source de vérité.
- `hub/graphify-out/GRAPH_REPORT.md` : carte du code (graphify). Préférer `graphify query "<question>" --graph hub/graphify-out/graph.json` à la relecture de fichiers. Mettre à jour : `graphify update hub` (local, sans IA).
- Ne pas relire `.claude/skills/asd-ste100` ni `ecc-*` (tiers, déjà évalués).

## Commandes
- Tests Hub : `cd hub && uv venv && uv pip install -e '.[dev]' && .venv/bin/pytest -q`
- Démo : `cd hub && SB_DEMO=1 SB_SCHEDULER=0 .venv/bin/uvicorn app.main:app --port 8080` puis http://localhost:8080 (jeton `demo`)
- Infra : `docker compose -f infra/docker-compose.yml --env-file infra/.env config -q`

## Règles non négociables
1. Données SENSIBLES (identité, santé, banque, impôts, enfants) : jamais vers une IA cloud. Ollama local ou rien.
2. Mails : brouillons préparés automatiquement. Envoi UNIQUEMENT après un clic explicite « Valider et envoyer » de l'adulte propriétaire de la boîte. Jamais d'envoi automatique. Aucun paiement ni réservation automatique. Aucune donnée de patient dans le système (agenda pro = plages de travail seulement).
3. Aucun secret dans Git (`.env` ignoré). Exemple : `*.env.example`.
4. Textes pour la famille : français simplifié (skill `sb-francais-simple`).
5. Toute modification de l'API : mettre à jour `docs/03-ARCHITECTURE.md` et les tests.
