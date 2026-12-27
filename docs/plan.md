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

## [x] Étape 2 : saison 2026/27 en cours

Script : `python calcul/saison.py 2026`, environ une minute et demie de calcul après le téléchargement. Réglages de la version B figés dans `modeles/opta_reglages.json`, rien n'est réentraîné.

- Minimum de minutes proportionnel à l'avancement : 772 au 26 décembre 2026 (751 matchs de championnat sur 1 752).
- La course au titre simule aussi les matchs restants. Les tours de Ligue des champions sont déduits des dates.
- Pas de prévision du vote en cours de saison : titres et prix manquent encore.

**Contrôles**

| Contrôle | Résultat |
|---|---|
| Le script redonne 2025/26 de l'étape 1 | accord des rangs 0,9995, mêmes 12 premiers |
| Buts en Liga de Raphinha, Mbappé et Yamal | 24, 17 et 12, comme les sources publiques |
| Saisons 2017/18 à 2025/26 de l'application | inchangées |

**Que vaut un classement de fin décembre ?** Même calcul arrêté au 27 décembre des trois saisons passées :

| Saison | Rang en décembre du futur premier | Top 10 de décembre encore dans le top 10 final | Encore dans le top 30 |
|---|---|---|---|
| 2023/24 | 1er | 3 | 9 |
| 2024/25 | 2e | 4 | 10 |
| 2025/26 | 1er | 5 | 9 |

Trois saisons, c'est peu : ce repère donne un ordre de grandeur.

## [x] Étape 3 : mise à jour depuis l'interface

- Action GitHub `saison.yml` : recalcule 2026/27 et remet le site à jour. Trois déclencheurs : le bouton « Run workflow », chaque lundi à 17 h 17 UTC (18 h 17 au Bénin), ou une modification du calcul.
- Dans l'application, « Mettre à jour les résultats » ouvre cette action. Aucun jeton dans la page : seul le propriétaire du dépôt peut la lancer.
- `calcul/controle.py` bloque la publication si des matchs ou des buts disparaissent, ou si le classement paraît incomplet. La version en ligne reste alors en place.

**Contrôle** : première exécution réelle le 27 décembre 2026, réussie en deux minutes, calcul et mise en ligne compris. Un faux fichier (matchs et buts retirés) est bien refusé.

À savoir :

- L'artefact Claude ne se met pas à jour tout seul : la version vivante est le site.
- En août 2027, changer `SAISON` dans `saison.yml` et `DERNIERE` dans `app.js`.

## [x] Étape 4 : modèle des votants v2

**Règles fixées le 27 décembre 2026, avant le calcul.**

- **Données** : tous les joueurs évalués (environ 900 par saison) des huit éditions 2018 à 2026, sans 2020, recalculés avec la source Opta. Le premier essai ne portait que sur
  les joueurs de l'application, en partie choisis parce qu'ils avaient des votes : son résultat (votes multipliés par 0,4) est à confirmer.
- **Mesure** : chaque édition est prédite par un modèle qui ne l'a pas vue. On compare l'erreur (entropie croisée) à celle des critères de la v1, réappris sur les mêmes données.
- **Un critère est gardé** s'il réduit l'erreur moyenne d'au moins 0,02 **et** l'améliore sur au moins 6 éditions sur 8.
- **Ordre des essais**, chacun ajouté à ce qui est déjà gardé :
  1. saison vide : ni titre, ni titre de buteur, ni record ;
  2. prix du meilleur joueur d'un des cinq championnats ;
  3. joueur UEFA de l'année (remis avant le vote, jusqu'en 2023) ;
  4. Ligue Europa et Ligue Conférence ;
  5. record ;
  6. modèle allégé, sans coupe nationale, triplé ni meilleur buteur : gardé s'il ne fait pas moins bien.
- Les prix remis en même temps que le Ballon d'Or ou après (Kopa, Gerd Müller, The Best) sont exclus : on ne les connaîtrait pas.
- Le vrai test de cette v2 sera le Ballon d'Or 2027 : ces huit éditions servent à la construire.

**Résultat (27 décembre 2026)** : `calcul/votants.py`, modèle dans `modeles/m3_v2.json`, détail dans `resultats/rapport_08.json`.

| Essai | Erreur | Gain | Éditions améliorées | Décision |
|---|---|---|---|---|
| Critères de la v1, réappris | 3,260 | | | point de départ |
| + saison vide | 3,204 | 0,056 | 7 sur 8 | **gardé** |
| + meilleur joueur d'un championnat | 3,197 | 0,007 | 5 sur 8 | écarté |
| + joueur UEFA de l'année | 3,231 | -0,027 | 4 sur 8 | écarté |
| + Ligue Europa, Ligue Conférence | 3,204 | 0,000 | 4 sur 8 | écarté |
| + record | 3,191 | 0,013 | 4 sur 8 | écarté |
| Modèle allégé | **3,140** | 0,064 | 6 sur 8 | **gardé** |

- **Saison vide** : votes multipliés par 0,26 à autres critères égaux, entre 0,19 et 0,33 quand on retire une édition. Avec la régularisation de la v1, 0,40 comme dans le premier essai.
- **Le vainqueur** est trouvé 5 fois sur 8, comme avec la v1, et toujours dans les trois premiers. Le top 10 commun reste à 6,9 sur 10 : le gain porte surtout sur la répartition des votes.
- **Limites** : l'idée est venue de ces mêmes éditions, et huit éditions, c'est peu. Les prix de championnat sont incomplets (Liga avant 2023/24 surtout).
- La v1 reste affichée pour les saisons passées. La v2 sert à partir de 2026/27.

## [ ] Étape 5 : mérite v2

**Règles fixées le 27 décembre 2026, avant le calcul.** La v1 reste figée pour les saisons jusqu'à 2025/26 ; la v2 du mérite servira à partir de 2026/27.

- **Mesure** : la même que pour la v1. L'apport d'un joueur en première moitié de saison annonce-t-il ce qu'il fait au-dessus de l'attendu en seconde moitié ?
  Cible identique pour toutes les versions : buts et passes au-dessus de l'attendu, en championnat et en Ligue des champions. Neuf saisons, mêmes joueurs, au moins 600 minutes dans chaque moitié.
- Une récompense juge ce qui a été fait : compter plus de matchs est juste par principe. On demande donc de **ne pas dégrader** la mesure.

| Essai, dans cet ordre | Gardé si |
|---|---|
| 1. Coupes nationales et supercoupes | corrélation en baisse de 0,005 au plus, et buts attendus justes à 10 % près dans ces matchs |
| 2. Ligue Europa et Ligue Conférence | mêmes conditions |
| 3. xG partout où ils existent, Ligue des champions comprise | corrélation au moins égale |
| 4. Penalty : mérite partagé avec le joueur fauché | corrélation en baisse de 0,005 au plus |

**Poids d'un match**, choisis avant de voir le classement (un match ordinaire de championnat vaut 1) :

| Compétition | Premiers tours | 8e | Quart | Demi | Finale |
|---|---|---|---|---|---|
| Coupe nationale | 0,5 | 0,75 | 1 | 1,25 | 2 |
| Coupe de la Ligue anglaise | 0,5 | 0,5 | 0,75 | 1 | 1,5 |
| Supercoupes nationales | | | | 1 | 1,25 |
| Supercoupe d'Europe, Coupe intercontinentale | | | | 1,25 | 1,5 |
| Ligue Europa (poules 1, barrage 1,25) | | 1,5 | 1,75 | 2,25 | 3 |
| Ligue Conférence (poules 0,75, barrage 1) | | 1,1 | 1,25 | 1,5 | 2 |

- Un titre ne rapporte rien en soi : on compte ce que le joueur fait dans ces matchs, au-dessus de l'attendu.
- Penalty obtenu : le joueur fauché reçoit la moitié de la valeur d'un penalty (0,38 but), moins ce qu'obtient en moyenne un joueur de son poste. Le tireur garde sa part actuelle.
- Niveau des clubs de divisions inférieures : une seule correction, réglée sur 2017/18-2022/23 et contrôlée sur 2023/24-2025/26.

**Essai 5, ajouté après les quatre premiers** (sa règle est écrite avant sa mesure). Le contrôle des buts attendus montre un biais déjà présent en v1 :
un joueur moyen marque 18 % de plus que prévu en Bundesliga, 0 % en Liga. L'attendu ignore qu'on marque plus dans certaines compétitions.

- Correction : les buts attendus d'une compétition sont multipliés par (buts marqués + 100) / (buts prévus + 100), sur la saison et les deux précédentes.
- Gardé si la corrélation ne baisse pas de plus de 0,005, avec l'ancienne cible comme avec la cible corrigée, **et** si l'écart entre championnats se réduit sur 2023/24-2025/26.

## [ ] Étape 6 : verdict

- Remplir `calcul/palmares.py` pour 2026/27 (titres, buteurs, prix), puis lancer `votants.prevoit`.
- À la fin de 2026/27, figer la v2 et déposer la prévision **avant** l'annonce du Ballon d'Or 2027.
- Comparer ensuite au vote.
