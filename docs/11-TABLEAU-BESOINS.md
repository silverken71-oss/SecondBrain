# Tableau de bord familial — besoins validés

Date : 2026-12-01. Sources : 3 séries de questions à choix + dépôt `table-et-panier`.

## 1. Profil du foyer

- 2 adultes, 1 enfant ou plus de moins de 6 ans (crèche, nounou ou maternelle).
- L'écran est regardé **en passant**, à tout moment → **une seule disposition**, toujours la même.
- Notifications téléphone : **urgent seulement**.
- Répartition : **équitable et visible** → couleur par personne + charge de la semaine.

## 2. Contenu retenu

| Bloc | Ce qui s'affiche sur l'écran | Source des données | Version |
|---|---|---|---|
| Semaine (7 pages) | RDV, anniversaires, **qui dépose / qui récupère** l'enfant (2 aimants par jour) | Agenda familial (CalDAV) + anniversaires des contacts | V1 |
| À faire | Post-it par personne : tâches, rappels, **corvées en rotation** | Tâches CalDAV + module corvées (nouveau) | V1 |
| Charge de la semaine | Barre par adulte : nombre de tâches et de corvées | Calculé | V1 |
| Routine enfant | Pictogrammes matin et soir (dents, habits, cartable, pyjama) + **étoiles** gagnées | Module routines (nouveau) | V1 |
| Sac pour demain | « Doudou, change, tenue de rechange, crème solaire » selon le jour et la météo | Règles + agenda + météo | V2 |
| Météo + tenue | Maintenant / après-midi + conseil (« parapluie à 16 h ») | Open-Meteo (gratuit, sans clé — à vérifier) | V1 |
| Menu | Repas du jour et du lendemain + lien vers Table & Panier | **Table & Panier** (lecture du menu du foyer) | V1 |
| Courses | Liste + **stocks bas** (couches, lait, pharmacie, ménager) | CalDAV « Courses » + module stocks (nouveau) | V1 / V2 |
| Mots entre parents | 1 à 3 post-it « message » écrits depuis le téléphone | Hub (nouveau) | V1 |
| À surveiller | Papiers qui expirent, factures à payer cette semaine, santé (« RDV pédiatre mardi 9 h », « vaccin à prévoir en janvier »), maison et voiture | Paperless, Hub (factures, entretiens), agenda | V1 |
| Budget du mois | Jauge en pourcentage seulement | Saisie manuelle ou import CSV de la banque (pas de connexion bancaire) | V2 |
| Idées de sorties | 2-3 idées pour le week-end, adaptées à l'âge et à la météo, autour de Reims | Skill Claude hebdomadaire | V2 |
| Veille | Diaporama de photos de famille | Dossier Nextcloud « Écran » | V2 |

## 3. Règles pour l'écran partagé

- Santé : seulement titre + date. Jamais de diagnostic, de résultat ou de traitement.
- Argent : **montants affichés** sur l'écran (choix du foyer). Les invités peuvent les voir.
- Mails : nombre seulement.

## 4. Menus : Claude propose, vous validez

1. Chaque week-end, Claude propose les menus de la semaine. Il tient compte de la saison, d'un jeune enfant et des recettes de Table & Panier.
2. Vous validez dans Table & Panier.
3. Table & Panier fait la liste de courses du Drive. Le tableau affiche le menu.

Intégration technique (décidée) : Table & Panier reçoit une adresse en lecture seule `GET /api/menu` protégée par un jeton secret propre au foyer. Le Hub lit le menu du jour et du lendemain. Aucune écriture.

## 5. Nouveaux modules à construire

1. Corvées en rotation (liste, fréquence, rotation entre les adultes).
2. Routines enfant (pictogrammes, étoiles, remise à zéro chaque jour).
3. Qui dépose / qui récupère (planning par jour de la semaine + exceptions).
4. Mots entre parents.
5. Factures et abonnements (nom, montant, échéance, fréquence).
6. Stocks (seuil bas → ajout aux courses).
7. Connecteurs : météo (Open-Meteo), Table & Panier (lecture), anniversaires (CardDAV).

## 6. Décisions complémentaires (2026-12-01)

- Veille : diaporama de photos après 3 min sans activité, écran noir après 15 min, la souris rallume le tableau.
- Argent : montants visibles sur l'écran.
- Table & Panier : modifié pour exposer le menu (lecture seule, jeton).
- Ordre de construction : 1) quotidien enfant (qui dépose/récupère, routines + étoiles, corvées en rotation, charge de la semaine, mots entre parents) ; 2) météo + menus + courses/stocks ; 3) admin et argent ; 4) veille photos, sac pour demain, sorties.
