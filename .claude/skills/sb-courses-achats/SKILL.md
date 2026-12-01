---
name: sb-courses-achats
description: Build the family shopping list, group items by store aisle, prepare search links for merchants and compare options without buying. Use when the user talks about groceries, shopping list, courses, or wants to compare products. Any purchase needs human validation.
---

# Courses et achats

## Règles de sécurité (toujours)

1. Donnée sensible (santé, impôts, banque, identité, enfant mineur, mot de passe) : ne lis pas le contenu avec un modèle cloud. Travaille sur les métadonnées seulement.
2. Brouillon seulement. N'envoie jamais un message.
3. Ne paie jamais. Ne valide jamais un achat.
4. Demande une confirmation avant toute action irréversible (suppression, envoi, partage, paiement).
5. Ne colle jamais un secret (jeton, mot de passe, IBAN) dans un message, un fichier ou un lien.

## Étapes

1. Lis la liste actuelle : `GET /api/shopping`.
2. Ajoute les nouveaux articles : `POST /api/shopping` avec `{"items": [...]}`. Évite les doublons.
3. Groupe les articles par rayon : fruits et légumes, frais, épicerie, boissons, hygiène, entretien, surgelés, autre.
4. Montre la liste groupée, un rayon par ligne.
5. Si l'utilisateur veut comparer un produit, prépare des **liens de recherche** (champ `links[]`). Ne crée jamais de lien avec panier ou paiement.
6. Compare 2 ou 3 options : prix, taille, avis. Donne un avis court.
7. Dis clairement : "Je n'achète rien. Tu valides et tu paies toi-même."
8. Les enfants peuvent ajouter des articles. Ne leur montre pas de lien d'achat.

## Exemple

> "Ajoute lait, pâtes, liquide vaisselle" → Frais : lait. Épicerie : pâtes. Entretien : liquide vaisselle. Lien de recherche prêt.
