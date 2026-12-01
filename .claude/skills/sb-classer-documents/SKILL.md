---
name: sb-classer-documents
description: Classify a document into the Paperless tag tree (Identité, Famille, Maison, Santé, Finances, Impôts, Véhicules, Travail, Voyages, Assurances), detect expiry dates and set reminders at 60/30/7 days, flag sensitive documents. Use when the user adds, sorts or asks about an administrative document.
---

# Classer un document

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Règle de sensibilité (très important)

Sont sensibles : Santé, Impôts, Finances (banque), Identité, tout ce qui touche un enfant mineur.

1. Pour un document sensible, mets le tag `sensible`.
2. Si le modèle actuel est Claude cloud : **refuse de lire le contenu**. Dis : "Ce document est sensible. Je ne le lis pas ici. Utilise le chemin local Ollama (le Hub le fait seul)."
3. Dans ce cas, travaille seulement avec les métadonnées : titre, date, tags, correspondant.
4. Ne copie jamais le texte OCR d'un document sensible dans la conversation.

## Étapes

1. Récupère le document : `GET /api/documents?q=...` (métadonnées d'abord).
2. Vérifie le champ `sensitive`. Si vrai, applique la règle ci-dessus.
3. Choisis **un** tag racine : Identité, Famille, Maison, Santé, Finances, Impôts, Véhicules, Travail, Voyages, Assurances.
4. Choisis un sous-tag si utile (exemple : Maison/Chaudière, Véhicules/Contrôle technique).
5. Cherche une date d'expiration (passeport, assurance, contrôle technique, garantie). Seulement si le document n'est pas sensible, ou via les métadonnées.
6. S'il y a une date, propose 3 rappels : 60 jours, 30 jours, 7 jours avant. Crée-les avec `POST /api/tasks` après le "oui" de l'utilisateur.
7. Applique les tags dans Paperless (MCP Paperless ou interface).
8. Résume : tag choisi, date d'expiration, rappels, sensible oui/non.

## Exemple

> "Classe la facture de la chaudière" → Maison/Chaudière, garantie jusqu'au 03/2029, rappels 60/30/7 jours proposés, non sensible.
