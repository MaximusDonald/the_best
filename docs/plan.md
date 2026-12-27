# Plan de la suite

But : évaluer une saison **avant** l'annonce du Ballon d'Or, depuis l'application. Une étape n'est cochée qu'après contrôle de ses résultats.
Les réglages de la v1 restent figés. Les idées et leurs résultats sont dans [v2.md](v2.md).

## [x] Étape 1 : retrouver la v1 avec la nouvelle source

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

**Résultat (27 décembre 2026)**, version B : poids v1, notes ClubElo du 1er août prolongées par notre calcul.

| Contrôle | Seuil | 2025/26 | 2024/25 | 2023/24 |
|---|---|---|---|---|
| Buts à un près | 98 % | 100 % | 100 % | 100 % |
| Accord des rangs | 0,90 | **0,91** | 0,86 (manqué) | 0,75 (manqué) |
| Top 10 commun | 7 | 8 | 9 | 8 |
| Top 30 commun | 21 | 26 | 24 | 23 |
| Même premier | dans les 3 | 1er | 1er | 1er |

Validée pour la saison demandée, avec trois réserves :

- **Les deux saisons de contrôle manquent le seuil des rangs.** Repère : la v1 comparée à elle-même en retirant ses matchs au sort donne 0,67 à 0,73 en médiane.
  L'écart entre les deux sources est donc plus petit que l'incertitude propre du classement.
- **Trois corrections faites après un premier essai à 0,84** : ailiers d'un 4-3-3 lus comme avant-centres, tirs au but comptés comme penaltys,
  milieux de côté lus comme ailiers. Les deux premières sont des erreurs de lecture ; la troisième a été choisie sur 2017/18-2022/23. Seuils inchangés.
- **Écarts restants** : Vinicius (-5), Kane (-6), Vitinha (-8), Bellingham (+9), Güler (+7). Causes : poste habituel contre poste joué, passes décisives comptées
  plus strictement par Opta, construction approchée.

ClubElo est gardé (détail dans v2.md). La version avec les xG de la Ligue des champions (C) n'atteint pas le seuil (0,88) : elle change le modèle, elle sera jugée à l'étape 5.

## [ ] Étape 2 : saison 2026/27 en cours

- Calculer le mérite provisoire et l'ajouter à l'application, marqué « en cours ».
- Utiliser la version B validée à l'étape 1.
- Minimum de minutes proportionnel à l'avancement de la saison.

## [ ] Étape 3 : mise à jour depuis l'interface

- Une action GitHub refait le calcul et remet le site à jour, à la demande ou à date fixe.
- Aucun jeton dans la page : le bouton mène à l'action GitHub.

## [ ] Étape 4 : modèle des votants v2

- Ajouter la « saison sans titre, sans titre de buteur et sans record » (votes multipliés par 0,4 dans l'essai).
- Tester les prix de championnat et les trophées UEFA.

## [ ] Étape 5 : mérite v2

- Compter les matchs de coupes nationales et de supercoupes.
- Tester les xG de la Ligue des champions (version C du notebook 07).
- Tester les autres idées de v2.md, une par une.

## [ ] Étape 6 : verdict

- À la fin de 2026/27, figer la v2 et déposer la prévision **avant** l'annonce du Ballon d'Or 2027.
- Comparer ensuite au vote.
