---
name: sb-consigne
description: Turn a free-form text or voice instruction into Hub API calls (POST /api/commands with dry_run, then confirm). Use when the user gives a natural-language order such as "rappelle-moi de...", "ajoute aux courses...", "note que...".
---

# Transformer une consigne en action

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Étapes

1. Lis la consigne de l'utilisateur. Si elle est floue, pose **une** question.
2. Envoie l'essai : `POST /api/commands` avec `{"text": "...", "dry_run": true}`.
3. Lis la réponse : `intent`, `params`, `preview`.
4. Montre l'aperçu en français simple : "Je vais créer la tâche X pour le jeudi 4 décembre."
5. Demande : "Je le fais ?"
6. Si l'utilisateur dit oui : renvoie la même consigne avec `"dry_run": false`.
7. Dis le résultat en une phrase. Donne l'id créé.
8. Si l'utilisateur dit non : change la consigne et recommence à l'étape 2.
9. Si le Hub ne comprend pas, utilise l'API directe (`/api/tasks`, `/api/shopping`, ...) après confirmation.
10. Un rôle "enfant" peut seulement : courses et ses tâches. Ne tente rien d'autre.

## Exemples

| Consigne | Appel |
|---|---|
| "Ajoute du lait et des œufs" | intent shopping, items lait, œufs |
| "Rappelle-moi jeudi d'appeler le plombier" | intent task, titre, due jeudi |
| "La chaudière a été entretenue aujourd'hui" | intent maintenance_done |
| "Qu'est-ce que j'ai demain ?" | intent calendar, lecture seule |

Exemple d'appel :

```
curl -X POST "$SB_HUB_URL/api/commands" \
  -H "Authorization: Bearer $SB_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"ajoute du lait","dry_run":true}'
```
