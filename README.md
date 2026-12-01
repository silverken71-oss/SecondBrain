# SecondBrain — le deuxième cerveau de la famille

Un seul endroit pour : mails, documents, agenda, tâches, rappels, courses, maison, voyages.
Serveur **en ligne gratuit** (Oracle), accessible **par Tailscale seulement**. L'iMac de la maison sert d'**écran tableau** et de **coffre de sauvegarde**. **0 € par mois**. Partageable avec la famille. Fonctionne **hors ligne**.

## Comment ça marche

| Brique | Rôle |
|---|---|
| **Nextcloud** | Vos fichiers, l'agenda, les tâches, les courses. Synchro sur Android et iPhone. |
| **Paperless-ngx** | Lit (OCR) et classe vos papiers automatiquement. Rappelle les dates d'expiration. |
| **Hub** (créé ici) | L'écran « Aujourd'hui ». Consignes par la voix. Brouillons de mails. Maison et voyages. |
| **Claude + skills** | Le « gros cerveau » : trier les mails, préparer un voyage, revue de la semaine. |
| **Ollama** (option) | IA locale pour les documents sensibles. Rien ne sort de la maison. |
| **Tailscale** | Accès sécurisé depuis l'extérieur. Aucun port ouvert. |

Règles : l'outil **prépare**, vous **validez**. Aucun mail envoyé, aucun achat, aucune réservation sans vous.
Les données sensibles (identité, santé, banque, impôts, enfants) ne vont jamais vers une IA en ligne.

## Essayer tout de suite (mode démo, sans compte)

```bash
cd hub && uv venv && uv pip install -e '.[dev]'
```

```bash
SB_DEMO=1 SB_SCHEDULER=0 .venv/bin/uvicorn app.main:app --port 8080
```

Ouvrir http://localhost:8080 et entrer le code `demo`.

## Documentation

1. [Prompt amélioré et décisions](docs/01-PROMPT-AMELIORE.md)
2. [Étude des outils existants](docs/02-ETUDE-OUTILS.md)
3. [Architecture et API](docs/03-ARCHITECTURE.md)
4. [Installation](docs/04-INSTALLATION.md)
5. [Guide d'utilisation](docs/05-GUIDE-UTILISATION.md)
6. [Sécurité](docs/06-SECURITE.md)
7. [Skills Claude et MCP](docs/07-SKILLS-ET-MCP.md)
8. [Ce que vous devez faire vous-même](docs/08-ACTIONS-HUMAINES.md)
9. [iMac : écran et coffre de sauvegarde](docs/09-IMAC-ETAPE-1.md)
10. [Serveur en ligne (Oracle gratuit)](docs/10-SERVEUR-EN-LIGNE.md)

## Tests

- Backend : `cd hub && .venv/bin/pytest -q` (120 tests)
- Bout en bout (PWA + vrai backend démo) : `cd hub && SB_BACKEND=real node web/dev/smoke.mjs` (18 contrôles)
- Infra : `docker compose -f infra/docker-compose.yml --env-file infra/.env.example config -q`

## Arborescence

```
hub/app      Backend FastAPI (connecteurs, routeur IA, consignes)
hub/web      Application PWA (hors ligne, voix)
hub/tests    Tests
infra/       docker compose, Caddy, scripts (installation, sauvegarde)
infra/cloud/         serveur en ligne (Oracle gratuit)
infra/imac/          iMac : écran kiosque + coffre de sauvegarde
infra/maison-leger/  variante de secours : tout sur l'iMac
.claude/     Skills Claude (sb-* en français, + asd-ste100, ecc-*)
docs/        Documentation en français simplifié
DESIGN.md    Charte graphique du Hub
```
