---
name: sb-voyage
description: Prepare a family trip - checklist (ID validity over 6 months, insurance, health, home care), bookings folder, reminder timeline, pre-filled booking links. Use when the user plans a trip or holiday. Never pays or books automatically.
---

# Préparer un voyage

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Étapes

1. Demande : destination, dates, voyageurs. Une question à la fois.
2. Crée le voyage : `POST /api/trips` avec titre, dates, destination.
3. Génère la check-list : `POST /api/trips/{id}/checklist`.
4. Complète la check-list avec ces points :
   - **Papiers** : passeport et carte d'identité valides **plus de 6 mois** après le retour. Visa si besoin.
   - **Assurance** : voyage, annulation, rapatriement, carte bancaire.
   - **Santé** : carte européenne, vaccins, médicaments, ordonnances.
   - **Maison** : arrosage des plantes, courrier, chauffage en mode hors-gel, volets, poubelles.
   - **Valise** : adaptateurs, chargeurs, vêtements selon la météo.
5. Vérifie la date d'expiration des papiers avec `GET /api/documents/expiring?days=365`. Ne lis pas le contenu des pièces d'identité.
6. Crée un dossier "Voyages/<destination> <année>" pour les réservations (Nextcloud ou Paperless, tag Voyages).
7. Propose une frise de rappels : J-60 papiers, J-30 assurance, J-14 transport, J-7 valise, J-2 maison. Crée-les après le "oui".
8. Prépare des liens de réservation pré-remplis (destination, dates, voyageurs). **Tu ne réserves pas. Tu ne paies pas.**
9. Résume : ce qui est prêt, ce qui manque, prochaine date.

## Exemple

> "On part à Lisbonne du 5 au 12 avril" → Passeport de Léa expire en juillet : OK. Assurance : à vérifier. 6 rappels proposés.
