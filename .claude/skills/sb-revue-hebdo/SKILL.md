---
name: sb-revue-hebdo
description: Weekly family review, usually on Sunday - done and late tasks, agenda for the next 7 days, expiring documents, 3 priorities, short French summary with optional ntfy push. Use when the user asks for the weekly review, a summary of the week, or what is coming up.
---

# Revue de la semaine

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Étapes

1. Lis l'état du jour : `GET /api/today`. Lis les alertes `warnings[]` s'il y en a.
2. Lis les tâches : `GET /api/tasks`. Sépare : faites cette semaine, en retard, à venir.
3. Lis l'agenda : `GET /api/calendar?days=7`.
4. Lis les documents qui expirent : `GET /api/documents/expiring?days=60`. Donne seulement titre et date.
5. Lis les entretiens dus : `GET /api/house/maintenance`.
6. Choisis **3 priorités** pour la semaine. Une phrase chacune.
7. Écris le résumé. Pas de budget ni de chiffres d'argent. Format :
   - Fait : ...
   - En retard : ...
   - Cette semaine : ... (jour par jour)
   - Documents à renouveler : ...
   - 3 priorités : 1) ... 2) ... 3) ...
8. Garde le texte court : 15 lignes au maximum. Applique la skill `sb-francais-simple`.
9. Si l'utilisateur dit "envoie-moi une notif" : envoie le résumé en 3 lignes sur ntfy (`POST` sur le sujet ntfy de la famille). Sans détail sensible.

## Exemple

> "Fais la revue de la semaine" → Fait : 8 tâches. En retard : 1 (appeler le plombier). 3 priorités : renouveler le passeport de Léa, ramonage, réunion école jeudi.
