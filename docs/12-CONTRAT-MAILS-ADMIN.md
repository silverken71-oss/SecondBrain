# Contrat API — mails, décisions, factures, planning pro

Source de vérité pour l'étape « mails et administratif ». Préfixe `/api`, JSON, jeton Bearer. Dates ISO 8601, fuseau Europe/Paris.

## Principes
- Le système lit les 3 boîtes, **étiquette** et prépare. Il ne déplace ni ne supprime aucun mail.
- Envoi seulement par `POST /decisions/{id}/send` avec `confirm: true`, par l'adulte **propriétaire** de la boîte (`owner` dans `SB_MAIL_ACCOUNTS`).
- Aucune donnée de patient. Agenda pro = plages de travail seulement.
- Stockage minimal : expéditeur, objet, date, résumé (≤ 200 caractères), proposition. Pas de corps complet en base.
- Données SENSIBLES → IA locale (Ollama) ou aucune IA (règle existante du routeur).

## Décisions (mails triés)

`category` ∈ `repondre`, `tache`, `facture`, `rdv`, `papier`, `info`, `pub`.

```json
GET /decisions?status=pending        (adulte ; seulement les boîtes dont il est propriétaire, sauf admin)
[{ "id": 12, "account": "gmail", "owner": "Paul", "from": "Mme X <x@ex.fr>", "subject": "…", "date": "2026-12-01T09:12:00+01:00",
   "category": "repondre", "summary": "Demande de confirmation pour la réunion de jeudi.",
   "proposal": { "draft": "Bonjour…" },
   "sensitive": false, "provider": "claude", "status": "pending" }]
```

`proposal` selon la catégorie :
- `repondre` : `{ "draft": str }`
- `tache` : `{ "title": str, "due": "YYYY-MM-DD" | null, "who": str | null }`
- `facture` : `{ "label": str, "amount": float | null, "due": "YYYY-MM-DD" | null, "attachment": str | null }`
- `rdv` : `{ "title": str, "start": iso, "end": iso | null, "location": str | null }`
- `papier` : `{ "attachment": str, "tags": [str] }` (déjà envoyé à Paperless avec le tag « à vérifier »)
- `info` : `{}` ; `pub` : `{ "unsubscribe": url | null }`

Actions :
- `POST /decisions/{id}/accept` `{ "edits": {…} }` → exécute la proposition (tâche CalDAV, facture, événement agenda, brouillon IMAP). Réponse : décision mise à jour + `result`.
- `POST /decisions/{id}/send` `{ "body": str, "confirm": true }` → envoi SMTP + copie dans « Envoyés » si le serveur ne le fait pas. 403 si pas propriétaire. 400 si `confirm` absent.
- `POST /decisions/{id}/regenerate` `{ "instructions": str }` → nouveau brouillon.
- `POST /decisions/{id}/ignore`.

## Factures et abonnements

```json
GET /bills?days=60     (enfant+ : lecture ; montants visibles, choix du foyer)
[{ "id": 3, "label": "Électricité", "amount": 84.2, "due": "2026-12-04", "recurrence": "monthly" | "yearly" | null,
   "paid": false, "source": "mail" | "manuel", "days_left": 3 }]
POST /bills (adulte) ; POST /bills/{id}/paid (adulte) → crée l'échéance suivante si récurrente ; DELETE /bills/{id} (adulte)
```

## Planning pro et conflits

```json
GET/PUT /pro/pattern   (adulte)  { "Paul": [{ "weekday": 0, "start": "08:00", "end": "19:00", "label": "Consultations" }] }
POST /pro/exception    (adulte)  { "member": "Paul", "date": "2026-12-08", "start": "08:00"|null, "end": "20:00"|null, "label": "Garde", "off": false }
DELETE /pro/exception?member=&date=
GET /pro/exceptions?member=&days=60 (adulte) [{ "member", "date", "start", "end", "label", "off" }]
GET /conflicts?days=14 (enfant+) [{ "date": "2026-12-02", "member": "Paul", "kind": "depose" | "recupere", "detail": "Dépose Léa 08:00 · consultations 08:00-19:00" }]
```

Heures par défaut de la garde si absentes : dépose 08:00, récupération 18:00 (`SB_CHILDCARE_DEFAULT_TIMES`).

## Mesure (« est-ce que ça m'allège ? »)

```json
GET /stats/mail?days=7 (adulte)
{ "received": 140, "auto_sorted": 131, "decisions": 22, "done": 18, "sent": 9, "ignored": 4,
  "by_category": { "pub": 61, "info": 40, … }, "est_minutes_saved": 95 }
```

`est_minutes_saved` = mails triés automatiquement × 0,5 min + brouillons envoyés × 3 min (hypothèse affichée, réglable).

## Tableau de bord (`/dashboard`, ajouts)

- `bills` : non payées, échéance ≤ 14 jours, avec montants.
- `conflicts` : 7 prochains jours.
- `decisions_count` : nombre de décisions en attente (adultes) — jamais le contenu sur l'écran partagé.
