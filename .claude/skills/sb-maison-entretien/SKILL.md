---
name: sb-maison-entretien
description: Home and car maintenance calendar (annual boiler service, chimney sweep, smoke detectors, VMC filters, car technical inspection, winter tires), warranties and invoice linking. Use when the user asks about house upkeep, equipment, warranties or maintenance due dates.
---

# Entretien de la maison

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Calendrier type

| Tâche | Fréquence |
|---|---|
| Chaudière : entretien | 1 fois par an |
| Ramonage | 1 à 2 fois par an |
| Détecteurs de fumée : test | tous les 6 mois |
| Filtres VMC : nettoyage | tous les 6 mois |
| Contrôle technique voiture | tous les 2 ans (1er : 4 ans) |
| Pneus hiver : pose et dépose | 2 fois par an |

## Étapes

1. Liste les équipements : `GET /api/house/items`. Ajoute les manquants avec `POST /api/house/items` (nom, pièce, marque, date d'achat, fin de garantie).
2. Liste les entretiens : `GET /api/house/maintenance`.
3. Pour chaque tâche du calendrier type absente, propose de la créer : `POST /api/house/maintenance` avec `every_days`.
4. Montre ce qui est en retard, puis ce qui arrive dans 30 jours.
5. Quand une tâche est faite : `POST /api/house/maintenance/{id}/done`. Le Hub recalcule la prochaine date.
6. Garanties : pour chaque équipement, dis la date de fin. Alerte si moins de 60 jours.
7. Factures : cherche la facture dans Paperless (`GET /api/documents?q=...`). Lie-la à l'équipement dans le champ `notes` (titre et id du document).
8. Si une facture est sensible (banque), garde seulement titre et id.

## Exemple

> "Qu'est-ce qui est dû pour la maison ?" → En retard : ramonage (depuis 15 jours). Dans 30 jours : test des détecteurs de fumée.
