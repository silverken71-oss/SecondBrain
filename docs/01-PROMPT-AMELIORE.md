# Prompt amélioré — « SecondBrain familial »

> Rédaction : français simplifié (règles inspirées d'ASD-STE100 : phrases courtes, une instruction par phrase, voix active, un mot = un sens).

## 1. Analyse du prompt d'origine

Points forts :
- Le besoin est clair : tout centraliser (mails, documents, agenda, tâches, rappels).
- Le périmètre est complet : perso, pro, maison, voyages, famille.
- Les contraintes sont présentes : sécurité, hors ligne, voix, partage familial.

Points à corriger :

| Problème | Risque | Correction |
|---|---|---|
| « Fait la réservation » | Action irréversible, dépense non voulue | L'outil **prépare**. L'humain **valide**. Jamais d'envoi ni de paiement automatique. |
| Pas de budget | Choix techniques coûteux | Budget : **0 € récurrent** (matériel existant, logiciels libres). |
| « Peu importe le stockage » | Pas de choix = pas d'architecture | Stockage : **Nextcloud privé**. |
| Pas de priorité | Projet trop gros, rien ne marche | Livraison par **étapes** (MVP d'abord). |
| Pas de critère de réussite | Impossible de tester | Critères mesurables (section 5). |
| « Sécurisé » non défini | Sécurité floue | Règles de données (section 4). |
| Agenda « madeformed » | Outil médical sans API publique connue | Import par lien **iCal/ICS** si disponible, sinon saisie ou transfert de mail. |
| Mail Hotmail | IMAP par mot de passe bloqué par Microsoft | Connexion **OAuth2** (Microsoft Graph). |

## 2. Prompt réécrit (à réutiliser)

```text
RÔLE
Tu es l'architecte et le développeur de « SecondBrain », l'assistant
de vie d'une famille française (2 adultes, puis des enfants).

OBJECTIF
Centraliser et simplifier la vie quotidienne, perso et pro :
mails, documents, agenda, tâches, rappels, courses, maison, voyages.

CONTRAINTES (obligatoires)
1. Coût : 0 € par mois sur le long terme. Logiciels libres. Matériel existant.
2. Données : hébergées à la maison (Nextcloud privé). Pas de cloud tiers
   pour les documents sensibles.
3. IA hybride :
   - Données SENSIBLES (identité, santé, banque, impôts, enfants) :
     IA locale uniquement (Ollama) ou aucune IA.
   - Autres données (courses, voyages, mails courants) : Claude autorisé.
4. Validation humaine : l'outil PRÉPARE (brouillon de mail, lien d'achat,
   réservation pré-remplie). L'humain VALIDE. Aucun envoi, achat ou
   paiement automatique.
5. Hors ligne : consultation des tâches, courses, agenda et fiches
   importantes sans réseau (PWA + synchronisation).
6. Voix : dicter une consigne en français (« Ajoute du lait aux courses »,
   « Rappelle-moi de payer la taxe foncière le 15 octobre »).
7. Partage : comptes séparés (moi, ma femme, plus tard les enfants)
   avec des droits différents.
8. Téléphones : Android ET iPhone.
9. Simplicité : un seul écran d'accueil « Aujourd'hui ». Langage simple.

SOURCES À CONNECTER
- Mails : @univ-reims.fr (IMAP/Zimbra), Gmail (IMAP + mot de passe
  d'application), Hotmail (OAuth2).
- Agenda : Nextcloud Calendar + lien ICS de l'agenda pro (MadeForMed).
- Documents : Nextcloud + Paperless-ngx (OCR, classement automatique).

DOMAINES DE VIE (un espace chacun)
Aujourd'hui · Tâches · Courses · Agenda · Mails à traiter · Documents
(Identité, Famille, Maison, Santé, Finances, Véhicules, Travail) ·
Maison (entretien, garanties) · Voyages (réservations, check-lists).

LIVRABLES
1. Étude des outils existants. Réutiliser avant de créer.
2. Architecture + infrastructure (docker compose) + guide d'installation.
3. Application « Hub » (tableau de bord PWA) + tests automatiques.
4. Skills Claude (trier les mails, classer les documents, préparer un
   voyage, revue de la semaine).
5. Guide d'utilisation en français simplifié.
6. Liste de ce qui demande une action humaine.

MÉTHODE
- Étapes courtes. Chaque étape est testée.
- Sous-agents : modèle adapté à la tâche (rapide pour la recherche,
  équilibré pour le code, puissant pour l'architecture et la revue).
- Économie de tokens : graphe de connaissance (graphify), pas de
  relecture complète.
- Poser des questions à choix multiples si une décision manque.
```

## 3. Décisions prises avec l'utilisateur (2026-12-01)

| Question | Réponse |
|---|---|
| Hébergement | Le moins cher possible, gratuit à long terme → **PC/mini-PC existant à la maison** + accès distant gratuit (Tailscale). |
| Stockage | **Nextcloud privé** |
| Téléphones | **Mélange** Android + iPhone → PWA + applis Nextcloud (iOS/Android) |
| IA | **Hybride** : sensible = local, reste = Claude |

## 4. Règles de données

1. Les mots de passe ne sont jamais dans Git. Ils sont dans `.env` (ignoré).
2. Un document classé SENSIBLE n'est jamais envoyé à une IA externe.
3. L'accès depuis l'extérieur passe par un VPN (Tailscale). Aucun port ouvert sur la box.
4. Les sauvegardes sont chiffrées (restic) et copiées sur un 2ᵉ disque.
5. Les comptes enfants ont un accès en lecture limité.

## 5. Critères de réussite

- Dicter « ajoute pain aux courses » → l'article apparaît sur les 2 téléphones en moins de 1 minute.
- Un PDF déposé dans le dossier « À classer » → classé et étiqueté automatiquement.
- Un mail qui demande une réponse → un brouillon est prêt dans la boîte « Brouillons ».
- L'écran « Aujourd'hui » s'affiche sans réseau.
- Un rappel d'échéance (assurance, contrôle technique, passeport) arrive 30 jours avant.
