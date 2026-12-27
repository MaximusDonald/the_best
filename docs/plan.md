# Plan de la suite

But : évaluer une saison **avant** l'annonce du Ballon d'Or, depuis l'application. Une étape n'est cochée qu'après contrôle de ses résultats.
Les réglages de la v1 restent figés. Les idées et leurs résultats sont dans [v2.md](v2.md).

## [ ] Étape 1 : retrouver la v1 avec la nouvelle source

Transfermarkt et Understat ne suivent plus la saison en cours. On refait 2025/26 avec les données Opta (`pannadata`), avec les **poids et réglages de la v1, sans réentraîner**.
Notebook : `07_source_opta.ipynb`.

Critères fixés le 27 décembre 2026, **avant** le calcul, à remplir pour 2025/26 et contrôlés aussi sur 2023/24 et 2024/25 :

| Contrôle | Seuil |
|---|---|
| Buts identiques à un but près | 98 % des joueurs communs |
| Accord des rangs sur les joueurs de l'application | 0,90 |
| Joueurs communs dans le top 10 | 7 sur 10 |
| Joueurs communs dans le top 30 | 21 sur 30 |
| Premier de chaque classement | dans les 3 premiers de l'autre |

Test inclus : **ClubElo** pour le niveau des clubs. Gardé seulement s'il prévoit mieux les matchs des saisons non utilisées pour les réglages,
sous une forme utilisable en 2026/27 (l'archive s'arrête au 1er septembre 2026).

## [ ] Étape 2 : saison 2026/27 en cours

- Calculer le mérite provisoire et l'ajouter à l'application, marqué « en cours ».
- Minimum de minutes proportionnel à l'avancement de la saison.

## [ ] Étape 3 : mise à jour depuis l'interface

- Une action GitHub refait le calcul et remet le site à jour, à la demande ou à date fixe.
- Aucun jeton dans la page : le bouton mène à l'action GitHub.

## [ ] Étape 4 : modèle des votants v2

- Ajouter la « saison sans titre, sans titre de buteur et sans record » (votes multipliés par 0,4 dans l'essai).
- Tester les prix de championnat et les trophées UEFA.

## [ ] Étape 5 : mérite v2

- Compter les matchs de coupes nationales et de supercoupes.
- Tester les autres idées de v2.md, une par une.

## [ ] Étape 6 : verdict

- À la fin de 2026/27, figer la v2 et déposer la prévision **avant** l'annonce du Ballon d'Or 2027.
- Comparer ensuite au vote.
