# DESIGN.md — SecondBrain Hub

Format inspiré de `VoltAgent/awesome-claude-design` (fichier DESIGN.md lu par Claude).
Style propre au projet : calme, lisible, familial. Aucune marque copiée.

## Principes
1. **Un écran = une question.** « Qu'est-ce que je fais aujourd'hui ? »
2. **Gros boutons, peu de texte.** Utilisable d'une main, par un enfant.
3. **Couleur = domaine de vie**, jamais décoration.
4. **Hors ligne visible** : un bandeau discret dit « Hors ligne — données du HH:MM ».
5. **Action humaine explicite** : tout ce qui part vers l'extérieur a un bouton « Vérifier puis valider ».

## Jetons (CSS custom properties)
```css
:root {
  --bg: #F7F6F3; --surface: #FFFFFF; --text: #1F1F1F; --muted: #6B6B6B; --line: #E6E4DF;
  --accent: #2F6FEB; --ok: #2E7D4F; --warn: #B7791F; --danger: #C0392B;
  /* domaines */
  --d-today: #2F6FEB; --d-tasks: #7C5CC4; --d-shopping: #2E7D4F; --d-calendar: #0E7C86;
  --d-mail: #B7791F; --d-docs: #5B6472; --d-house: #A0522D; --d-travel: #C2417A;
  --radius: 14px; --gap: 12px; --tap: 48px;
  --font: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --fs-1: 1.75rem; --fs-2: 1.25rem; --fs-3: 1rem; --fs-4: .875rem;
}
@media (prefers-color-scheme: dark) {
  :root { --bg:#151515; --surface:#1F1F1F; --text:#EDEDED; --muted:#A0A0A0; --line:#2C2C2C; }
}
```

## Composants
- **Carte domaine** : surface blanche, rayon 14px, liseré gauche 4px couleur du domaine, titre + compteur.
- **Barre de consigne** (toujours en bas) : champ texte + bouton micro 🎤 (56px). Placeholder : « Dites ou écrivez une consigne… ».
- **Aperçu de consigne** : feuille du bas avec l'intention reconnue en phrase simple + boutons « Valider » / « Annuler ».
- **Ligne de tâche** : case à cocher 24px, titre, date à droite en `--muted`. Retard = date en `--danger`.
- **Navigation** : barre du bas, 5 entrées max : Aujourd'hui · Courses · Tâches · Documents · Plus.
- **Badge sensible** : 🔒 + texte « Sensible — IA locale seulement ».

## Texte
Français simplifié : phrases ≤ 15 mots dans l'interface, verbes à l'infinitif sur les boutons (« Ajouter », « Valider »), pas de jargon.

## Accessibilité
Contraste AA minimum, cibles tactiles ≥ 48px, navigation clavier, `aria-live` pour les résultats de consigne, respect de `prefers-reduced-motion`.
