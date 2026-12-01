---
name: sb-trier-mails
description: Triage the family's 3 mailboxes (univ-reims pro, Gmail, Hotmail). Use when the user asks to sort mail, check inboxes, reply to emails, or extract tasks and deadlines from messages. Creates DRAFTS only, never sends.
---

# Trier les mails

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Étapes

1. Liste les mails récents des 3 boîtes : pro (univ-reims), Gmail, Hotmail. Utilise `GET /api/mails` ou le serveur MCP mail.
2. Classe chaque mail dans une seule catégorie : **répondre**, **à lire**, **à classer**, **pub**.
3. Si le mail semble sensible (santé, banque, impôts), ne lis que l'expéditeur et l'objet. Marque-le "sensible".
4. Montre un tableau court : boîte, expéditeur, objet, catégorie.
5. Pour chaque mail "répondre", écris une réponse dans le ton de l'utilisateur : polie, courte, directe. Pas de formule longue.
6. Crée un **brouillon** : `POST /api/mails/{account}/{id}/draft` ou l'outil MCP "brouillon". N'envoie rien.
7. Cherche les dates limites et les actions à faire. Pour chacune, propose une tâche : `POST /api/tasks` avec titre et date.
8. Attends le "oui" de l'utilisateur avant de créer les tâches.
9. Si une pièce jointe est un document administratif (facture, contrat, attestation), propose de l'envoyer dans Paperless. Puis applique la skill `sb-classer-documents`.
10. Les mails "pub" : propose de les archiver. Ne les supprime pas sans accord.
11. Termine par un résumé : nombre de mails par catégorie, brouillons créés, tâches créées.

## Exemple

> "Trie mes mails" → 12 mails : 3 à répondre, 4 à lire, 2 à classer, 3 pub. 3 brouillons créés. 1 tâche proposée : "Renvoyer le formulaire cantine avant le 12/12".
