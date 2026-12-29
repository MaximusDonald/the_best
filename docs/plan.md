# Plan de la suite

But : évaluer une saison **avant** l'annonce du Ballon d'Or, depuis l'application. Une étape n'est cochée qu'après contrôle de ses résultats.
**Règle du projet (27 décembre 2026) : toutes les saisons ont le même modèle de calcul**, même celles où les données sont moins complètes. Quand le modèle change, on recalcule toutes les saisons.
La v1 et ses résultats sont archivés dans `archives/v1`. Les idées et leurs résultats sont dans [v2.md](v2.md).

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

## [x] Étape 5 : mérite v2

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

**Résultat (27 décembre 2026)**, 10 436 joueurs-saisons. Corrélation avec la seconde moitié de saison :

| Version | Corrélation | Écart avec la précédente | Saisons améliorées | Décision |
|---|---|---|---|---|
| Départ (version B) | 0,3345 | | | |
| 1. + coupes nationales, supercoupes | 0,3317 | -0,0029 (± 0,0038) | 5 sur 9 | **gardé** |
| 2. + Ligue Europa, Ligue Conférence | 0,3332 | +0,0015 (± 0,0020) | 6 sur 9 | **gardé** |
| 3. + xG partout | 0,3434 | **+0,0102** (± 0,0019) | 9 sur 9 | **gardé** |
| 4. + penalty obtenu | 0,3448 | +0,0013 (± 0,0011) | 5 sur 9 | **gardé** |
| 5. + niveau de buts par compétition | 0,3421 | -0,0026 (± 0,0006) | 1 sur 9 | écarté |

- **Buts attendus** des clubs des cinq championnats, sur les saisons de contrôle (réel / prévu) : coupes nationales 1,07 après une correction de -17 points Elo pour les divisions
  inférieures ; Ligue Europa et Conférence réunies 1,08, mais Ligue Europa seule 1,11.
- **Essai 5 écarté malgré sa règle** : il la respecte à la lettre, mais ne corrige presque rien (Bundesliga 1,20 à 1,18) et prévoit moins bien 8 saisons sur 9.
- **Effet sur le classement** : 8 joueurs communs dans le top 10 de 2025/26 et de 2026/27, 10 en 2024/25, 6 en 2023/24.
- **Votants** : ils suivent mieux l'ancien mérite (erreur 3,14 contre 3,18). Le modèle de l'étape 4 reste inchangé et se calcule avec les options de la v1.

**Problèmes ouverts**

- L'attendu reste trop bas là où l'on marque beaucoup : Bundesliga, Premier League et surtout Ligue des champions. Les joueurs de ces compétitions sont un peu avantagés, en v1 comme en v2.
- Le Community Shield et les supercoupes d'Allemagne et d'Italie manquent dans la source : seules celles d'Espagne et de France comptent.
- Avant 2022/23, des matchs de coupe manquent en Italie et en France.

## [x] Étape 5 bis : biais entre compétitions, puis même modèle partout

**Règles fixées le 27 décembre 2026, avant le calcul.**

1. **Correction** : pour chaque saison et chaque compétition, ce qu'on attend d'un joueur (buts, xG, passes, xA, construction) est multiplié par (total réel + 50) / (total attendu + 50),
   tous joueurs de champ confondus, attendu calculé avec la force réelle de leur équipe. Une seule formule, sans réglage par saison ni par championnat.
2. **Gardée si** la corrélation avec la seconde moitié de saison ne baisse pas de plus de 0,005, avec l'ancienne cible comme avec la cible corrigée,
   **et si** un facteur calculé sur la première moitié d'une saison ramène la seconde moitié à 10 % près, dans chaque championnat et en Ligue des champions (neuf saisons réunies).
3. **Même modèle partout** : les dix saisons sont recalculées avec le mérite retenu, les mêmes postes et le même modèle des votants, réappris sur ce mérite avec les critères de l'étape 4.
   Pour une édition passée, le vote affiché est celui d'un modèle qui n'a pas vu cette édition. On accepte une petite perte sur les votes pour n'avoir qu'un seul mérite.

**Résultat de la correction (27 décembre 2026)**

| Contrôle | Résultat | Condition |
|---|---|---|
| Seconde moitié de saison, réel / attendu, avant puis après | Bundesliga 1,15 puis 1,00 ; Premier League 1,06 puis 1,00 ; Ligue des champions 1,18 puis 1,04 | remplie |
| Corrélation, cible corrigée | 0,3274 puis 0,3303 | remplie |
| Corrélation, ancienne cible | 0,3448 puis 0,3345 (-0,0103 ± 0,0019) | **non remplie** |
| Juge neutre : joueurs d'un même championnat, matchs de championnat seuls | 0,3298 puis 0,3259 (-0,0039 ± 0,0012) | ajouté après coup |

**Gardée malgré la condition manquée.** L'ancienne cible contient le biais : elle récompense le modèle qui a le même. Le juge neutre, ajouté après avoir vu ce résultat, ramène la perte à 0,004.
Une petite perte de prévision reste donc réelle : c'est le prix de championnats comparables. La correction répare aussi la xA de la Ligue Conférence, deux fois trop haute dans la source.

**Même modèle partout** : dix saisons recalculées par `calcul/toutes.py`.

- Nouveau premier au mérite dans trois saisons : Messi en 2020/21 (avant : Haaland), Salah en 2021/22 (Benzema), Mbappé en 2023/24 (Kane). Six à neuf joueurs communs dans le top 10 selon la saison.
- Votants, réappris sur ce mérite avec les critères de l'étape 4 : erreur 3,189 sur les éditions non vues (3,140 avec l'ancien mérite). Vainqueur trouvé 5 fois sur 8, toujours dans les quatre premiers.
- Palmarès recalculé par la même règle : 473 fiches sur 477 identiques à la v1, 4 complétées à la main.
- Fin décembre, refait avec ce modèle : le futur premier était 3e, 1er et 1er ; 7, 5 et 7 joueurs du top 10 y restaient.

**Saisons dégradées, gardées avec le même calcul** : matchs de coupe incomplets en Italie et en France avant 2022/23 ; dix matchs de Premier League absents en 2017/18 et en 2022/23 ;
Ligue 1 2019/20 arrêtée ; xA absente des coupes nationales, estimée partout de la même façon.

## Étape 5 ter : postes, construction et Niveau

**Règles fixées le 27 décembre 2026, avant le calcul.** Départ : deux remarques de Susanoo (Modrić 2017/18, Cristiano Ronaldo 2018/19). Ces deux cas servent à comprendre, pas à juger :
on ne règle rien pour les faire monter. Tout ce qui est gardé s'applique aux dix saisons.

### [x] A. Postes mélangés

Un joueur qui change de poste (Kramarić en a occupé six en 2018/19) était jugé sur le seul plus fréquent. On attend désormais de lui la moyenne des postes, pondérée par ses minutes à chacun.
Gardé si la corrélation avec la seconde moitié de saison ne baisse pas de plus de 0,005, avec la cible de chaque version et avec le juge neutre (même championnat).

### [x] B. Construction (testée, écartée du mérite) : faire avancer le ballon et le récupérer

- Valeur d'une action (entrée dans le dernier tiers, entrée dans la surface, passe réussie en zone avancée, dribble, récupération, interception, tacle, ballon perdu) : ce qu'elle ajoute
  à la différence d'xG de l'équipe dans le match, à force égale. Apprise sur 2017/18-2022/23, signe imposé (positif, sauf ballon perdu).
- Le joueur reçoit la valeur de ses actions, moins ce que fait en moyenne un joueur de ses postes dans une équipe comparable.
- **Juge** : la note de construction des onze titulaires, mesurée en première moitié de saison, aide-t-elle à prévoir la différence d'xG des matchs de la seconde moitié,
  une fois connus la force des équipes, leur première moitié et l'apport offensif des onze ?
- Gardée si son effet est positif et net sur 2017/18-2022/23 (plus de deux fois son incertitude) **et** si elle réduit l'erreur sur 2023/24-2025/26. Son poids dans le mérite est alors celui que donne ce test, entre 0 et 1.

### [x] C. Niveau, séparé du mérite

- **Niveau du moment** : apport par 90 minutes au-dessus de l'attendu, tous matchs confondus, où les matchs récents comptent plus. Il se lit la veille de chaque compétition : on compare ensuite ce que le joueur y a fait à ce niveau.
- La vitesse d'oubli et la prudence envers les joueurs qui ont peu joué sont réglées sur 2017/18-2022/23, en prévoyant les matchs des 45 jours suivants.
- Gardé s'il prévoit mieux que la moyenne de la saison en cours, sur 2023/24-2025/26, et mieux aussi les matchs de tournoi et d'élimination directe.
- **Niveau long terme** : même calcul, avec un oubli lent fixé d'avance (deux ans). Classement à part.
- Ni l'un ni l'autre n'entre dans le mérite, qui juge seulement la saison.

### Résultats (28 décembre 2026)

**A. Gardé, malgré une condition manquée.** Chaque version gagne avec sa propre cible (-0,038 avec l'ancienne, +0,001 avec la nouvelle) : l'erreur de poste est aussi dans la cible.
Juge ajouté après coup, sans attendu dans la cible : prévoir les buts et passes bruts de la seconde moitié de saison. Erreur 22,6 contre 23,1, mieux sur 9 saisons sur 9.
Kramarić passe de la 8e à la 21e place en 2018/19.

**B. Écartée, comme le prévoyait la règle.** À force égale, un onze riche en joueurs qui font avancer le ballon ne crée pas plus de danger ensuite : l'effet est négatif (4 fois son incertitude) sur 2017/18-2022/23,
et négatif chacune des neuf saisons. Le mérite ne change donc pas sur ce point. Le rang des milieux pour les entrées dans le dernier tiers est affiché sur la fiche, à titre d'information.

**C. Gardé.** Mémoire retenue : deux ans ; 1 350 minutes de prudence.

| Prévoir les matchs des 45 jours suivants (erreur) | Réglage 2017-2022 | Contrôle 2023-2025 |
|---|---|---|
| Saison en cours seule | 34,40 | 33,74 |
| Mémoire de 60 jours | 34,72 | 34,39 |
| Mémoire de 180 jours | 33,10 | 32,88 |
| **Mémoire de deux ans** | **32,45** | **32,45** |

- Mieux que la saison seule sur 9 saisons sur 9. Tournois et élimination directe, 2023-2025 : corrélation 0,34 contre 0,30, mieux sur 5 rendez-vous sur 8.
- La première mesure était faussée (joueurs et dates différents entre les deux versions) ; elle a été refaite à l'identique.
- **Un seul Niveau** : la mémoire la plus juste est aussi celle prévue pour le long terme. La forme récente seule prévoit moins bien.
- Le Niveau de 2017/18 s'appuie sur les saisons 2014/15 à 2016/17 (2014/15 incomplète dans la source).

**Les deux cas de départ**

| | Mérite | Niveau |
|---|---|---|
| Cristiano Ronaldo 2018/19 | 23e puis 17e | 4e |
| Duván Zapata 2018/19 | 22e puis 23e | 46e |
| Modrić 2017/18 | 157e puis 128e | 180e ; au Mondial, 3e milieu sur 76 pour les entrées dans le dernier tiers par match |

Modrić reste mal vu : son influence n'est pas dans ces chiffres, ou nos données ne savent pas la relier au jeu de l'équipe.

# Vers la v3

**Règles fixées le 28 décembre 2026, avant le calcul.** Départ : une revue extérieure du projet, et la découverte que la source donne chaque action de chaque match avec ses coordonnées.
La v2 est archivée dans `archives/v2` et sur la branche `v2`. Comme toujours, ce qui est gardé s'applique à toutes les saisons.

## [x] V3.1 : valeur des actions

**Idée (méthode VAEP)** : une action vaut ce qu'elle change aux chances de marquer, moins ce qu'elle change aux chances d'encaisser, dans les dix actions qui commencent avec elle.
Passes, conduites de balle, dribbles, centres, récupérations, interceptions, tacles, dégagements, ballons perdus : tout est jugé avec la même règle, sans poids choisi par nous.

- **Modèles** appris une fois pour toutes sur les cinq championnats de 2013/14 à 2016/17, donc sur aucune saison évaluée.
- **Les tirs sont exclus** : la finition les compte déjà. La valeur des actions **remplace** la création et la construction, elle ne s'y ajoute pas.
- Un joueur est comparé à ce que font les joueurs de ses postes, dans une équipe et face à un adversaire comparables. Chaque compétition est ramenée à sa propre moyenne, comme à l'étape 5 bis.
- Unité : le but. Poids dans le mérite : 1, comme la finition.

**Contrôle des modèles** (condition préalable), sur 2017/18-2025/26 : chances prévues justes à 10 % près au total et dans chaque championnat, et meilleures qu'un modèle qui ne connaît que la position du ballon.

**Pourquoi changer de juge.** Le test qui a écarté la construction demandait de prévoir la suite de la saison. Avec lui, même la production offensive déjà dans le mérite n'a pas d'effet net (0,7 fois son incertitude) :
il ne sait pas départager. Et prévoir n'est pas mesurer ce qui a été fait. Nouveaux juges :

1. **Juge principal, le terrain.** Pendant un match, l'équipe domine-t-elle plus quand ses joueurs bien notés sont sur le terrain ? On compare chaque période de jeu à la moyenne de la même équipe dans la même saison, à score, terrain,
   nombre de joueurs et adversaire égaux. La note d'un joueur est calculée **sans le match jugé**. Mesure : différence d'xG de la période.
2. **Régularité** : la note calculée sur les matchs pairs ressemble-t-elle à celle des matchs impairs ? Mesurée à l'intérieur de chaque poste.

**Gardée si** : effet positif et net (plus de deux fois son incertitude) sur 2017/18-2022/23, erreur plus basse que la version actuelle sur 2023/24-2025/26, et régularité au moins égale à celle de la création et de la construction actuelles.
Le rang des milieux et défenseurs nommés au Ballon d'Or est regardé pour information : il ne décide de rien.

**Précisions écrites avant le calcul des juges :**

- L'effet demandé est celui de la valeur des actions **en plus** de la finition et des penaltys, qui sont dans le même calcul. Incertitude calculée en regroupant les périodes d'un même match.
- « Erreur » : les effets sont appris sur 2017/18-2022/23 puis appliqués tels quels à 2023/24-2025/26, pour la version avec la valeur des actions et pour la version avec création et construction.
- Note d'un joueur : apport par 90 minutes de la saison, sans le match jugé, ramené vers zéro par 900 minutes ajoutées. Matchs des cinq championnats et de la Ligue des champions.
- Régularité : joueurs d'au moins 900 minutes, rangés par poste détaillé.
- L'attendu de chaque poste est appris sur 2014/15-2016/17.
- Le premier contrôle des modèles, fait sur 12 % des actions, donne 0,896 pour les buts encaissés en Espagne, juste hors de la limite. Il est refait sur toutes les actions des cinq championnats ; c'est ce résultat complet qui compte.

**Le juge principal était faux, il est corrigé.** Il donnait un effet négatif même à la finition. Cause : retirer le match jugé de la note tout en comparant à la moyenne de la saison fait baisser la note quand le match est bon.
Preuve sur des données simulées où aucun joueur n'a d'effet : effet trouvé de -51 fois son incertitude. **Correction** : la note vient d'une moitié des matchs de la saison, tirée au hasard, et juge l'autre moitié ; la moyenne de l'équipe est prise dans cette autre moitié.
Cette correction a été faite après avoir vu un premier résultat, mais ce résultat ne valait rien pour aucune version, l'actuelle comprise. Les autres conditions n'ont pas bougé.

**Résultat : écartée sous cette forme.**

| | Création + construction (actuelles) | Valeur des actions |
|---|---|---|
| Effet en plus de la finition, 2017/18-2022/23 | +0,50 (5,5 fois l'incertitude) | +0,36 (4,3 fois) |
| Erreur de contrôle, 2023/24-2025/26 (sans note : 7,34923) | **7,34430** | 7,34503 |
| Régularité | **0,402** | 0,394 |

Contrôle du nouveau juge : 12 séries simulées sans effet donnent en moyenne +0,35 fois l'incertitude, avec un écart-type de 1,36 au lieu de 1. **L'incertitude est donc multipliée par 1,36 dans toutes les décisions qui suivent** (écrit avant le calcul de V3.1 bis).

Acquis important : avec un juge qui marche, la finition (5,6 fois l'incertitude) et la création + construction actuelles sont validées pour la première fois.

Par famille, sur 2017/18-2022/23 seulement : passes (+0,46) et conduites (+0,56) utiles ; pertes (-0,59) et dribbles (-1,16) à l'envers : la règle punit ceux qui touchent beaucoup le ballon ; défense sans effet visible.

## [x] V3.1 bis : progression du ballon

**Règle, écrite avant le calcul.** Progression = valeur des passes et des conduites seulement. L'action juste avant un tir de son équipe est retirée : la création (passe) ou la finition (conduite) la comptent déjà.

- **Versions comparées**, poids fixes : création + construction (actuelle) ; création + progression ; création + construction + progression ; ces deux dernières avec un poids de progression de 0,5 ou 1 ; création seule.
- **Choix** : erreur la plus basse sur 2017/18-2022/23, la somme finition + penaltys + version entrant avec un seul coefficient, comme dans le mérite.
- **Gardée si** : effet de la progression positif et net (plus de deux fois l'incertitude) en plus du reste sur 2017/18-2022/23 ; erreur plus basse que l'actuelle sur 2023/24-2025/26 ; régularité du total au moins égale à celle du total actuel.
- C'est le dernier essai sur les actions pour la v3 : s'il échoue, le mérite garde sa création et sa construction.

**Résultat : pas gardée dans le mérite, une condition sur trois manque.**

| Version | Erreur 2017/18-2022/23 | Erreur de contrôle | Régularité |
|---|---|---|---|
| Création seule | 6,65198 | 7,34447 | 0,410 |
| **Création + construction (actuelle)** | 6,65139 | 7,34413 | 0,421 |
| Création + progression | 6,65069 | 7,34267 | 0,443 |
| Création + construction + progression (choisie par la règle) | **6,65023** | **7,34248** | **0,460** |

- Erreur de contrôle plus basse : oui. Régularité au moins égale : oui.
- Effet propre de la progression, une fois le reste connu : +0,33 sur 2017/18-2022/23, soit **1,5 fois l'incertitude : il en fallait 2**. (Sur 2023/24-2025/26 : 2,3 fois, mais ce n'est pas la période fixée.)
- Le contrôle des modèles sur toutes les actions laisse aussi un cas hors limite : buts encaissés en Espagne, 0,894 (limite 0,90). Total : 0,995 et 0,934.

La mesure reste parlante (2017/18 : Messi, Neymar, Hazard en tête ; Modrić 25e sur 1 051). Elle est donc **affichée dans les fiches comme information, sans compter dans le score**. **Décision du 28 décembre 2026 : elle reste hors du score, à rejuger en juin 2027 avec la saison 2026/27 complète.**

## [x] V3.2 : Portugal et Pays-Bas

Des nommés comme Gyökeres, De Jong ou De Ligt n'étaient pas évalués.

- Mêmes calculs que pour les cinq championnats, force des clubs comprise. La finition, les postes et la valeur des actions gardent leurs modèles.
- **Contrôle par les transferts** : un joueur qui passe de ces championnats à l'un des cinq autres garde-t-il son niveau ? Si l'écart est net (deux fois son incertitude) sur les arrivées jusqu'en 2022/23,
  l'apport obtenu dans ces championnats est multiplié par un seul facteur, celui que donnent ces transferts, entre 0 et 1. Contrôlé sur les arrivées suivantes.
- Leurs coupes nationales ne sont pas comptées : limite affichée.

**Résultat : ajoutés, avec un facteur de 0,77.** Toutes les données nécessaires existent depuis 2017/18.

| Arrivées dans les cinq grands (au moins 900 minutes avant et après) | Joueurs | Écart avec ce que font les joueurs qui changent entre les cinq grands, pour 10 matchs |
|---|---|---|
| Jusqu'en 2022/23 | 168 | -0,26 but (2,9 fois l'incertitude) : net |
| Ensuite | 72 | -0,10 but (0,7 fois) : même sens, pas net |

- Le facteur de moindre erreur est 0,77. Il multiplie finition, création, construction et penaltys obtenus dans ces deux championnats, pas en Europe ni en sélection.
- Contrôle sur les bons joueurs (plus de 1 but au-dessus de l'attendu) : l'écart passe de -0,51 à -0,29 (± 0,26) jusqu'en 2022/23, et de -0,56 à -0,30 (± 0,36) ensuite. Un léger avantage peut donc rester : ces joueurs ne sont pas sous-évalués.
- L'équipe moyenne qui sert de repère reste celle des cinq grands championnats.
- Les classements par poste restent sur les cinq grands : ils ne tiennent pas compte de la force de l'adversaire.
- Votants, mêmes critères : un titre de champion au Portugal ou aux Pays-Bas évite la « saison vide », mais ne compte pas comme un titre d'un grand championnat.

## [x] V3.3 : Niveau

- Il s'appelle « Niveau offensif » tant qu'il ne contient pas la défense. Si la valeur des actions est gardée, il l'inclut et reprend le nom « Niveau ».
- Mémoire et prudence sont réglées de nouveau par la méthode de l'étape 5 ter.

**Résultat** : il s'appelle « Niveau offensif ». Mémoire 540 jours (730 avant), prudence 900 minutes (1 350 avant). Erreur sur 2023/24-2025/26 : 29,92 contre 31,25 sans mémoire ; meilleur que la saison seule chaque année, neuf fois sur neuf.

## [x] V3.4 : recalcul, contrôle, mise en ligne

- Toutes les saisons, les votants (mêmes critères), les postes et le palmarès.
- La mise à jour du lundi doit marcher sur GitHub avec les nouvelles données : vérifié le 28 décembre 2026, 2 minutes de calcul, contrôle réussi.
- Écartés de cette v3 : gardiens (choix du projet), effet de chaque action sur la victoire (double compte), rôles très fins et placement (données absentes).

**Résultats** (dix saisons, même calcul) :

- Joueurs évalués : 1 149 à 1 389 par saison, contre 917 à 1 082. Nommés non évalués : 19 au lieu de 27, dont 15 gardiens.
- Même premier que la v2 chaque saison. Entre joueurs déjà évalués, l'ordre ne bouge presque pas (corrélation de 0,9999 vérifiée sur 2017/18 et 2018/19).
- Nouveaux venus : Tadić 6e et Ziyech 20e en 2018/19, Haller 17e et Darwin Núñez 18e en 2021/22, Gyökeres 13e en 2024/25.
- Votants : vainqueur donné premier 5 fois sur 8 et toujours dans les quatre premiers, comme avant. Erreur 3,213 au lieu de 3,187 : les deux chiffres ne se comparent pas directement, huit nommés de plus reçoivent maintenant des votes à prévoir.

# Version 3.1 : fiabilité

**Règles fixées le 28 décembre 2026, avant le calcul.** Départ : une deuxième revue extérieure. Aucune nouvelle statistique n'entre dans le score.

## [x] V3.1-A : même modèle partout, garanti par le code

- Une **empreinte du modèle** (code du calcul, modèles et réglages) est écrite dans chaque saison publiée.
- L'action GitHub ne refait que la saison en cours si l'empreinte n'a pas changé. Sinon elle refait les dix saisons. Elle surveille aussi `modeles/`.
- La publication est bloquée si deux saisons ont une empreinte différente.
- Le cache est lié au code, aux réglages et au contenu des fichiers sources : si l'un change, la saison est refaite.
- Contrôle : un changement de réglage simulé doit déclencher le recalcul complet, refuser l'ancien cache et bloquer une publication mélangée.

**Résultat (28 décembre 2026)** : 12 essais de panne simulée réussis. Vérifié aussi en vrai : le nouveau code a été envoyé sans ses résultats, l'action a vu le changement et a refait les dix saisons seule, en 47 minutes, contrôle réussi.

## [x] V3.1-B : données identifiées

- `application/web/donnees/manifeste.json` : pour chaque saison, date du calcul, empreinte du modèle, fichiers sources (taille, SHA-256, date de collecte) et part des matchs joués qui ont des statistiques.

## [x] V3.1-C : correction entre compétitions sans le joueur évalué

- Le facteur appliqué à un joueur est calculé sans ses propres chiffres. Le +50 ne change pas.
- Adopté par principe : un joueur ne doit pas relever son propre attendu. Condition de sécurité : dans chacun des cinq grands championnats et en Ligue des champions, réel / attendu reste entre 0,95 et 1,05 sur les neuf saisons réunies.
- S'applique aux dix saisons.

**Résultat : adoptée.** Réel / attendu entre 0,994 et 1,022 dans les cinq grands championnats et en Ligue des champions (`tests/calibration_competitions.py`). Un premier contrôle donnait jusqu'à 1,09 : il ne regardait que les joueurs classés, qui font mieux que la moyenne.
Effet : 0,3 but au plus sur un score ; deux échanges de places voisines dans les dix premiers en dix saisons (9e et 10e, en 2018/19 et en 2026/27).

## [x] V3.1-D : 1 000 simulations du juge

- **But** : remplacer le facteur 1,36, tiré de 12 séries seulement. Conditions de la vraie décision : six saisons (2017/18-2022/23), même calcul, finition, création et construction dans le même modèle.
- **Série A, lien mécanique** (1 000 fois) : jeu tiré au hasard, note du joueur faite de la part de ce hasard tombée pendant ses minutes. Effet réel : zéro.
- **Série B, vraies notes** (1 000 fois) : vrais écarts du juge, dont le signe est tiré au hasard match par match. Effet réel de la progression : zéro.
- **Seuil** : la valeur que seulement 2,3 % des séries sans effet dépassent (l'équivalent de deux fois une incertitude juste). On garde le plus sévère des deux seuils, A ou B.
- **Conséquence pour la progression du ballon** : au-dessus du seuil, la question est rouverte et présentée au propriétaire du projet, car le contrôle de ses modèles a aussi un cas hors limite (Espagne, 0,894). Au-dessous, le verdict tient.
  Dans les deux cas, elle n'entre pas dans le score de cette version.
- Aussi mesurés : faux positifs du seuil actuel, et puissance pour des effets de 0,15 à 0,60.

**Résultat : le verdict tient.** La progression obtient 2,09 fois son incertitude, sous le seuil retenu.

| 1 000 séries sans effet | Écart-type | Seuil à 2,3 % |
|---|---|---|
| A, lien mécanique | 1,46 | **2,78** (2,56 à 3,06) |
| B, vraies notes | 0,98 | 1,86 (1,73 à 2,09) |

- Le facteur 1,36 (seuil 2,72) était donc proche. Sans lui, un seuil à 2 se tromperait 7,9 fois sur 100 dans la série A.
- Avec le seul contrôle B, la progression passerait. La règle garde le plus sévère.
- **Le juge est peu sensible** : un effet réel de 0,30 n'est vu que 19 fois sur 100, 0,45 : 56 fois, 0,60 : 87 fois. Ne pas passer ne prouve pas l'absence d'effet.
- Dans ce même calcul, finition (4,93) et construction (4,56) passent le seuil ; la création seule est juste au-dessous (2,76). Création et construction jugées ensemble : 5,5.

## [x] V3.1-E : fourchette de rang

- Chaque fiche affiche le rang entre lequel se place le joueur dans 90 % des 10 000 tirages déjà calculés (matchs retirés au sort, poids variés, incertitude de l'impact collectif).

# Version 3.2 : analyse d'un joueur

## [x] Page « Analyse d'un joueur »

- Recherche par nom, période au choix (saison, année civile, tout depuis 2017), comparaison avec un autre joueur.
- **Aucun serveur** : rien ne tourne au repos. Les chiffres de chaque match sont préparés pendant le calcul habituel, et la page ne charge que le paquet du joueur cherché (environ 54 Ko compressés).
- Qualités : place parmi les joueurs du même poste, saisons d'au moins 900 minutes dans les cinq grands championnats, 2017/18-2025/26. Information seulement : rien ne change dans le score.
- Contrôle : 683 fiches comparées aux classements en ligne (buts, passes, minutes, rang, fourchette), aucun écart ; 100 fiches tirées au hasard affichées sans erreur.
- Limites : début en août 2017, pas de rang au mérite par année civile, titres suivis seulement pour les joueurs classés, score à la 90e minute en cas de prolongation.

## [ ] Étape 6 : verdict

- Après le vote, ajouter 2026/27 aux tables de `palmares.py`, `prix.py` et aux votes, puis relancer `calcul/toutes.py`.
- Remplir `calcul/palmares.py` pour 2026/27 (titres, buteurs, prix), puis lancer `votants.prevoit`.
- À la fin de 2026/27, figer la v2 et déposer la prévision **avant** l'annonce du Ballon d'Or 2027.
- Comparer ensuite au vote.

## [x] V3.3-H — Saisons 2011/12 à 2016/17 (règles écrites le 28/12/2026, avant tout calcul)

But : seize saisons avec **le même calcul**. Aucun modèle n'est réappris. Les six saisons ajoutées sont hors apprentissage pour M2 et pour les votants.

**Ce qui manque avant 2017 et comment on le retrouve** (`calcul/complements.py`)

| Trou | Méthode |
|---|---|
| Calendrier 2011/12 et 2012/13 (hors Angleterre) | reconstruit depuis les feuilles de match |
| Minutes et titulaires (moins de 22 joueurs avec des minutes dans le match) | titulaire = joueur qui n'est pas « Substitute » ; minutes = remplacements et cartons rouges |
| Passes, zones, tacles, récupérations… (moins de 200 passes dans le match) | recomptés dans les événements, si le match y est |
| Postes jusqu'en 2013/14 | case de la feuille de composition, traduite avec les étiquettes de 2014-2018 : Opta appelait « attaquant » l'ailier d'un 4-2-3-1, puis « milieu offensif » |
| xA absente pour une compétition et une saison | xG du tir qui suit la passe, ramené à l'échelle de la xA connue en 2015/16 |

Le complément s'applique à **toutes** les saisons, y compris récentes : des matchs de coupe sans minutes étaient ignorés depuis 2017.

**Quand la donnée n'existe pas** (Ligue des champions 2011-2015, coupes) : pas de mesure inventée. Un match sans passes connues compte pour les buts, l'xG et les passes décisives, sans xA ni construction. Même règle pour toutes les saisons.

**Passé** : 2010/11 est trop incomplet et reste dehors. L'impact (M1) de 2011/12 part donc du niveau de l'équipe seul, et le Niveau offensif démarre en 2011.

**Votants** : ils restent appris sur 2018-2026. Les éditions 2012 à 2017 sont prévues sans avoir servi : c'est un vrai test. De 2012 à 2015 le vote était celui de la FIFA (capitaines, sélectionneurs, journalistes) et jugeait l'année civile : l'écart est à lire avec prudence.

**Progression du ballon** : non affichée avant 2017, car son modèle a appris sur 2013-2017.

**Contrôles exigés avant la mise en ligne**

1. On efface minutes, titulaires, totaux et xA de 2016/17, on les reconstruit, et on compare les mérites : corrélation ≥ 0,98 et au moins 9 des 10 premiers communs. Sinon, on corrige la reconstruction.
2. Buteurs et passeurs des cinq championnats : écart nul ou expliqué avec les chiffres connus.
3. Au moins 95 % des matchs de championnat avec statistiques, 800 à 1 600 candidats par saison.
4. L'effet sur les classements 2017-2026 est mesuré et écrit ici, quel qu'il soit.
5. Le site dit clairement que ces six saisons sont moins détaillées.

### Résultats (28 décembre 2026)

| Contrôle | Résultat |
|---|---|
| 1. Reconstruction à l'aveugle de 2016/17 | corrélation des scores 0,998 ; 9 des 10 premiers communs ; 28 des 30 premiers |
| 2. Meilleurs buteurs des cinq championnats et de la C1, finales | les six saisons tombent juste |
| 3. Couverture en championnat | au moins 2 373 matchs sur 2 374 à 2 444 ; 1 171 à 1 338 joueurs classés |
| 4. Effet sur 2017-2026 | corrélation 0,995 à 0,9995 ; 9 ou 10 des 10 premiers communs |
| 5. Limite dite sur le site | encart « Saison moins détaillée » sur les six saisons |

**Ce qui a bougé depuis 2017.** De 30 à 55 matchs de coupe par saison étaient ignorés de 2017 à 2021 : ils comptent maintenant. Les Parisiens montent le plus (Mbappé 2020/21 : 26,8 à 32,2). En 2021/22, Benzema (35,7) passe devant Salah (34,8) ; l'écart reste dans la marge d'erreur.

**Votants.** Appris sur 2018-2026, ils placent le vrai vainqueur premier dans les six éditions 2012 à 2017 (4 à 6 joueurs communs dans le top 10). À relativiser : Messi et Ronaldo ont gagné toutes ces éditions, ce qui rend l'exercice plus facile. Erreur hors édition sur 2018-2026 : 3,206 (3,213 avant).

**Trouvé en route, grâce à une feuille de match externe de la finale de Ligue Europa 2012**

- 674 cas où un joueur avait un autre identifiant, ou aucun, dans les événements (Lampard, Arteta, Iraola…) ;
- 805 matchs où un double changement répétait le même sortant, surtout de 2011 à 2018. Les deux listes sont dans `modeles/corrections_opta.json`.

**Ajout aux règles, après le premier essai.** La source ne donne presque aucune passe décisive en Coupe de France (toutes saisons), dans les autres coupes avant 2014 à 2016 et au Portugal avant 2015. Sous 0,3 passe par but dans une compétition, les passes ne comptent ni pour ni contre le joueur. Même règle partout. `notebooks/08_passes_coupes.ipynb` vérifie si la base Transfermarkt de Kaggle peut combler ce trou.

**Limites.** Au Portugal, 34 joueurs environ n'ont pas de poste connu en 2011/12 et ne sont pas évalués. L'impact de 2011/12 n'a pas de passé.

## [x] V3.3-P — Passes décisives des coupes et du Portugal (règles écrites le 29/12/2026, avant calcul)

Le notebook 08 a tourné sur Kaggle (base Transfermarkt « player-scores », à partir de 2012/13).

**Contrôle de la base, avant usage.** Matchs reliés aux nôtres : presque tous (seule la FA Cup d'avant 2016 est absente chez nous). Joueurs reliés : 98,6 %. Buts identiques : 99,9 %. Là où Opta donne les passes, la corrélation par joueur et saison est de 0,96 et 97,6 % des passes d'Opta s'y retrouvent.

**Règle.** Dans une compétition et une saison où Opta donne moins de 0,55 passe par but (la normale est 0,65 à 0,77), on prend les passes de Transfermarkt, sans jamais en retirer une d'Opta. Ailleurs, rien ne change.

**Différence de définition.** Transfermarkt compte environ 15 % de passes en plus (penalty obtenu, ballon repoussé). L'attendu est déjà recalé sur le total de chaque compétition : cela ne favorise donc pas une compétition.

**Reste sans passes** : la Coupe de France (absente de cette base) et la saison 2011/12.

**Contrôle exigé** : les saisons non touchées gardent exactement leurs scores.

### Résultats (29 décembre 2026)

- 2 065 lignes complétées, dans 17 couples compétition-saison, de 2012/13 à 2018/19.
- Les saisons 2011/12 et 2019 à 2025 gardent leurs scores (écart d'arrondi de 0,2 au plus, dû aux tirages).
- Podium changé en 2013/14 : Bale passe 3e. Plus fortes hausses : Lahm 2012/13 (10,5 à 14,7, deux passes en finale de coupe), Suárez 2014/15 (32,4 à 36,6), Robben 2013/14 (20,2 à 24,1), Messi 2014/15 (78,2 à 81,3).
- Votants : inchangés (3,206 ; vainqueur prévu premier dans les six éditions 2012 à 2017).
- Le recalcul complet sur GitHub de la version précédente (1 h 35) redonne les mêmes résultats que la machine locale : écart maximal de 0,2 point sur les saisons finies.

## [x] V3.3-F — FA Cup de 2012/13 à 2015/16 (règles écrites le 29/12/2026, avant calcul)

Opta n'a aucune feuille de match de FA Cup avant 2016/17. On prend minutes, buts et passes décisives dans la base Transfermarkt du notebook 08.

- Seuls comptent les joueurs présents en Premier League avec l'un des deux clubs du match, la même saison.
- 2012/13 : les matchs, absents du calendrier, viennent aussi de cette base. Pour 2013/14 à 2015/16, on relie au calendrier existant (date, score, clubs).
- Même calcul qu'une autre coupe sans tirs connus : buts et passes décisives, sans xG ni construction. Le poste vient du championnat.
- Un penalty n'est pas distingué d'un autre but, comme dans les autres coupes sans tirs connus.
- 2011/12 reste sans FA Cup : la base commence en 2012/13.

**Contrôles exigés** : au moins 95 % des matchs avec un club de Premier League reliés ; au moins 95 % des joueurs de Premier League reliés ; finales et vainqueurs justes ; seules les saisons 2012/13 à 2015/16 changent (0,3 point au plus ailleurs).

### Résultats (29 décembre 2026)

- 191 matchs sur 191 reliés, 3 440 lignes joueur-match. Les 138 lignes laissées de côté (4 %) sont surtout des joueurs absents de Premier League cette saison-là : ils ne sont pas évalués.
- Demi-finales, finales et vainqueurs justes pour les saisons relues (Wigan 2013, Manchester United 2016).
- Seules les saisons 2012/13 à 2015/16 changent ; aucun premier ne change et le podium non plus.
- Plus fortes hausses : Alexis Sánchez 2014/15 (13,4 à 18,8), Mata 2012/13 (23,7 à 26,3), Payet 2015/16 (14,9 à 17,3).
- Votants : inchangés (3,206).

## [x] V3.4-P — Le Ballon d'Or de chaque poste (règles écrites le 29/12/2026, avant calcul)

Demande de Susanoo : un onglet à part, plus de postes, et dire qui mérite le Ballon d'Or à son poste. **Ce mérite est indépendant du mérite global** : autres qualités, autres poids, comparaison aux seuls joueurs du poste. Le score global ne change pas.

**Neuf postes**, pris dans la composition de chaque match ; un joueur est classé au poste où il a joué le plus.

- Ailier : côté d'une attaque à trois, d'un milieu à quatre, ou « milieu offensif gauche/droit » (4-2-3-1).
- Latéral : aussi le piston d'une défense à trois. La défense à trois se reconnaît à ses trois défenseurs centraux.
- Les gardiens restent dehors.

**Sept qualités** : buts (hors penalty), placement (xG des tirs que le joueur obtient, hors penalty), création, dribble (dribbles réussis), relance, récupération, duels. Chacune est comparée à la moyenne de la compétition et de l'équipe, à minutes égales. Championnat, coupes d'Europe et sélections ; cinq grands championnats.

**Poids, notre choix, fixés avant tout calcul**

| Poste | Buts | Placement | Création | Dribble | Relance | Récupération | Duels |
|---|---|---|---|---|---|---|---|
| Avant-centre | 35 | 25 | 15 | 5 | 5 | 5 | 10 |
| Ailier gauche ou droit | 25 | 15 | 30 | 15 | 5 | 7 | 3 |
| Milieu offensif | 15 | 10 | 35 | 10 | 20 | 7 | 3 |
| Milieu central | 5 | 5 | 20 | 5 | 35 | 20 | 10 |
| Milieu défensif | 0 | 0 | 10 | 5 | 35 | 30 | 20 |
| Latéral gauche ou droit | 0 | 0 | 25 | 10 | 25 | 25 | 15 |
| Défenseur central | 0 | 0 | 5 | 0 | 30 | 30 | 35 |

- Création d'un attaquant : passes clés, xA et passes décisives (sans les entrées dans la surface, qui avantagent les équipes à passes courtes). Autres postes : passes clés, xA, entrées dans la surface.
- Duels d'un avant-centre : duels aériens seulement.
- Mille tirages de poids (± 50 %) donnent la fourchette et la part des tirages où le joueur finit premier.
- Dribbles absents de la feuille de match : recomptés dans les événements, comme les autres mesures.

**Contrôles** : les nommés au Ballon d'Or, jamais utilisés, doivent rester vers le 81e centile de leur poste ou au-dessus en médiane (valeur de l'ancien classement). On note aussi le rang, chez nous, du joueur le mieux voté de chaque poste. Les poids ne seront pas retouchés pour améliorer ces chiffres.

**Ajout après le premier essai, avant le second : le temps de jeu.** L'ancien réglage, minutes / (minutes + 900), laissait gagner des joueurs peu utilisés (Muriel devant Messi en 2020/21). Règle de Susanoo : un joueur qui n'a pas joué, quelle qu'en soit la raison, doit être pénalisé. La note au-dessus de la moyenne du poste est donc multipliée par les minutes jouées, comme dans le mérite global. Ce choix est gardé quel que soit son effet sur les contrôles ; les poids des qualités ne bougent pas.

### Résultats (29 décembre 2026)

| Contrôle | Ancien (4 postes) | 1er essai | Retenu |
|---|---|---|---|
| Centile médian des nommés dans leur poste (348 cas) | 81 | 92 | **94** |
| Joueur le mieux voté du poste (top 10 du vote) : premier chez nous | - | 23 % | **31 %** |
| Le même, dans nos cinq premiers | - | 57 % | **60 %** |

- Avants-centres, ailiers et milieux offensifs : le mieux voté est 1er à 3e chez nous, en médiane.
- Point faible : milieux centraux (39e en médiane) et défenseurs centraux (20e, quatre cas). Iniesta, Modrić, De Bruyne et Bernardo Silva y sont bas : le vote y récompense surtout des titres et de grands matchs, que ce classement ne compte pas, et nos poids y favorisent le relanceur.
- Cristiano Ronaldo est le meilleur ailier gauche de 2011/12 à 2014/15.
- Le site a un onglet « Par poste » et un face-à-face entre vote prévu et vote réel pour chaque édition votée.
- Écarté par Susanoo le 29/12/2026 : ramener les championnats à 34 journées sur 38.

## [x] V3.4-O — Le XI de la saison (règles écrites le 29/12/2026, avant calcul)

Demande de Susanoo : un onze, où un joueur polyvalent peut changer de poste selon la formation ; formation tirée au hasard ou choisie d'après les dix joueurs de champ.

- **Six formations** : 4-3-3, 4-2-3-1, 4-4-2, 4-3-1-2, 3-5-2, 3-4-3. Dans un milieu à quatre, les côtés sont des ailiers ; dans une défense à trois, ce sont les latéraux.
- **Postes possibles d'un joueur** : ceux où il a joué au moins 20 % de ses minutes de titulaire et au moins 500 minutes (au prorata en cours de saison). Il y est jugé comme les joueurs de ce poste.
- **Valeur à un poste** : sa note du classement par poste, divisée par l'écart-type du poste, pour que les postes se comparent.
- **Choix** : pour chaque formation, l'affectation qui donne le total le plus haut aux dix joueurs de champ (calcul exact, pas de choix poste par poste). La formation retenue est celle du meilleur total.
- **Gardien** : le plus de buts évités, c'est-à-dire la qualité des tirs cadrés subis (xGOT) moins les buts encaissés, hors buts contre son camp, matchs commencés et joués au moins 80 minutes. Chaque compétition est ramenée à zéro en moyenne. Il sert au onze seulement : les gardiens restent hors du mérite.
- Le classement par poste ne change pas.

### Résultats (29 décembre 2026)

- Un onze complet pour les seize saisons et les six formations, un joueur ne pouvant occuper qu'une place. Classements par poste strictement inchangés.
- Formation retenue sur les quinze saisons finies : 4-4-2 (9 fois), 4-2-3-1 (3), 4-3-3 (1), 4-3-1-2 (1), 3-4-3 (1). Les écarts sont souvent minces : le site le dit.
- La polyvalence joue : De Bruyne milieu offensif (2019/20, 2020/21), Bellingham ailier gauche (2023/24), Valverde latéral droit (2024/25).
- Gardiens : Keylor Navas 2013/14 évite 18,4 buts, le plus haut total.
