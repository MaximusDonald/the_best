# Règles et architecture

## Découpage des saisons

| Rôle | Saisons |
|---|---|
| Historique (Elo et niveau passé des joueurs seulement) | 2014/15 à 2016/17 |
| Entraînement | 2017/18 à 2022/23 |
| Validation (réglages) | 2023/24 |
| Test | 2024/25 et 2025/26 |

Les saisons de test ne servent à aucun réglage. Pour M3 (votes), les éditions
2025 et 2026 sont le test ; 2020 n'a pas été attribuée.

## Rattachement des matchs à une saison

1. **Championnats et Ligue des champions** : saison de l'édition, quelle que soit
   la date (la fin de 2019/20 s'est jouée en août 2020).
2. **Tournois de sélections** : saison dans laquelle tombe le **premier match du
   tournoi**, avec une bascule au 1er août. Un tournoi n'est jamais coupé en deux.
3. **Autres matchs de sélections** (Ligue des nations, qualifications) : date du match,
   même bascule.

On utilise le début du tournoi et non sa fin : la Gold Cup 2021 a commencé le
10 juillet et fini le 1er août, elle aurait sinon changé de saison.

| Tournoi | Dates | Saison |
|---|---|---|
| Coupe du monde 2018 | juin-juil. 2018 | 2017/18 |
| CAN 2019 | juin-juil. 2019 | 2018/19 |
| Euro 2020 | juin-juil. 2021 | 2020/21 |
| Coupe du monde 2022 | nov.-déc. 2022 | 2022/23 |
| Euro et Copa América 2024 | juin-juil. 2024 | 2023/24 |
| CAN 2025 | déc. 2025-janv. 2026 | 2025/26 |
| Coupe du monde 2026 | juin-juil. 2026 | 2025/26 |

Pour M3 seulement, les éditions du Ballon d'Or jusqu'en 2021 utilisent l'année civile.

## Périmètre

Cinq grands championnats, Ligue des champions, tournois continentaux de sélections,
Coupe du monde. Ligue des nations incluse sans bonus « grand match ».
Hors périmètre : amicaux, Coupe du monde des clubs, coupes nationales de clubs.
Candidats : 1 800 minutes minimum ; gardiens classés à part.

## Source des xG

understat.com est hors ligne depuis novembre 2026. L'archive xGTables couvre
2017/18 à 2025/26, sans trou : l'entraînement commence donc en 2017/18.

## Minutes en sélection

| Tournoi | Source |
|---|---|
| Mondiaux 2018 et 2022, Euros 2020 et 2024, CAN 2023, Copa América 2024 | StatsBomb |
| CAN 2025, Mondial 2026 (jusqu'au 27 juin) | Transfermarkt |
| Mondial 2026 (phase finale) | ESPN |
| CAN 2019 et 2021, Copa América 2019 et 2021, Gold Cup, Coupe d'Asie | buteurs seulement |

## Modèles

- **Socle** : buts attendus (Poisson sur l'écart Elo et le terrain), enjeu du match
  par simulation, poids du match `1 + alpha * enjeu`.
- **M1, impact collectif** : ridge sur les segments de jeu ; cible = différence de xG
  (ou de buts) par 90 min. Le passé informe sur coéquipiers et adversaires, pas sur le candidat.
- **M2, contribution individuelle** : LightGBM Poisson pour la finition, la création et la
  construction ; sortie = réel moins attendu. Le nom du joueur n'est jamais une variable.
- **M3, votants** : ridge sur la part de points au Ballon d'Or. Ne participe pas au score final.
- **Score final** : M1 et M2 exprimés dans la même unité, les **buts au-dessus d'un joueur moyen**,
  puis combinés sur 10 000 tirages de poids, de `alpha` et d'échantillons bootstrap.
  Les rangs par poste, prévus au départ, ont été abandonnés : en 2023/24 ils plaçaient
  14 défenseurs dans les 30 premiers de M2, surtout des latéraux offensifs.

## Précisions du notebook 03

- **Niveau des championnats** : correction d'Elo réglée sur les matchs de Ligue des champions
  de 2017/18 à 2022/23, gardée seulement si elle prédit mieux 2023/24.
- **Attendu de M2** : mélange (poids `rho`) entre un joueur moyen dans la même équipe et un joueur
  moyen dans une équipe moyenne face au même adversaire.
- **Enjeu** : simulation de la fin de saison en championnat ; en coupe, 1 en finale puis divisé
  par deux à chaque tour en arrière. Multiplié par la difficulté du titre.
- **Penaltys** : marqué +0,5 but, raté −0,5 (poids tiré entre 0,25 et 0,75). Gardiens exclus.
- **Ligue des nations** absente : aucune source n'en donne les minutes.
- **Finale 2026 de la Ligue des champions** absente de Transfermarkt, reprise chez ESPN.
- Les classements 2024/25 et 2025/26 ne sont ni calculés ni affichés avant le gel des réglages.

## Poids des compétitions (notebook 04)

Un match ordinaire de championnat vaut 1.

| Tour | Ligue des champions | Coupe du monde | Tournois continentaux |
|---|---|---|---|
| Poules | 1,5 | 2 | 1,6 |
| Barrage / 16e | 1,75 | 2,25 | 1,8 |
| 8e | 2 | 2,5 | 2 |
| Quart | 2,5 | 3 | 2,4 |
| Demi | 3 | 3,5 | 2,8 |
| Finale | 4 | 5 | 4 |

Score = M2 + échelle x M1. L'échelle est apprise sur l'entraînement.
Ces poids sont un choix de valeurs ; ils ne sont pas réglés pour reproduire le Ballon d'Or.
Les trophées et les prix individuels servent à M3 (votants), pas au mérite.

## Gel de la v1 (27 décembre 2026)

Les réglages du mérite (M1, M2, poids des compétitions, échelle de M1) sont figés avant
l'ouverture des saisons de test 2024/25 et 2025/26. Toute nouvelle idée va dans `docs/v2.md`.

## M3, les votants (notebook 05)

- Cible : part des points du Ballon d'Or, modélisée par un softmax régularisé.
- Entraînement : éditions 2018, 2019, 2021, 2022, 2023. Contrôle : 2024. Test : 2025 et 2026.
- Critères : mérite, buts, passes, titres, triplé, prix de meilleur joueur, soulier d'or,
  matchs à élimination directe, renommée (votes de l'édition précédente), niveau du club, poste.
- Limites : les éditions 2018, 2019 et 2021 jugeaient l'année civile ; depuis 2024 chaque juré
  classe dix joueurs au lieu de cinq ; gardiens et joueurs hors des cinq championnats exclus.
- M3 ne modifie jamais le classement au mérite.
