# Données d'avant 2017/18 : inventaire

État au 28 décembre 2026. **Rien n'est intégré** : ni au calcul, ni au site. « Vérifié » veut dire que le fichier a été ouvert et compté.

## Ce que l'on peut faire, époque par époque

| Époque | Ce qui existe | Calcul possible |
|---|---|---|
| 2011/12 à 2016/17 | Opta (notre source) : chaque action des cinq grands championnats | Presque le modèle actuel |
| 2010/11 | Opta incomplet (aucun but de Messi en Liga, titulaires inconnus) | À écarter, ou à compléter avec FBref |
| 1995/96 à 2009/10 | FBref : matchs, minutes, buts, passes des cinq championnats | Modèle réduit : buts et passes contre l'attendu |
| 1988/89 à 1994/95 | FBref, sans la Ligue 1, et sans l'Angleterre avant 1992 ; passes incomplètes | Modèle réduit, plus incertain |
| Avant 1988 | Résultats, grands tournois, votes | Pas de classement de saison ; tournois seulement |
| Mondiaux 1966 à 2014, Euros 1980 à 2016 | Opta : actions, tirs, xG, minutes | Analyse complète du tournoi |

## 1. Notre source actuelle (pannadata, Opta) : vérifié

| Donnée | Cinq grands championnats | Ligue des champions | Coupes nationales |
|---|---|---|---|
| Actions avec coordonnées | complet depuis 2011/12 | depuis 2015/16 | surtout depuis 2016/17 |
| Tirs avec xG | complet depuis 2011/12 | depuis 2010/11 (125 matchs sur 160 environ) | très partiel |
| Buts et passes décisives | depuis 2011/12 | depuis 2010/11 | depuis 2010/11 (FA Cup : 2016/17) |
| Minutes et mesures par joueur | depuis 2015/16 | depuis 2015/16 | idem |

- Pays-Bas : actions depuis 2010/11. Portugal : partiel jusqu'en 2013/14, puis presque complet.
- **Minutes de 2011/12 à 2014/15 à reconstruire** : absentes de la plupart des fiches, mais les remplacements y sont (5,6 par match). Les autres mesures se recomptent depuis les actions.
- Tournois avec toutes les actions : Mondiaux 1966, 1970, 1974, 1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014 ; Euros 1980 à 2016 ; Copa América 2011, 2015, 2016 ; CAN 2013, 2015, 2017.
- Contrôle : Messi 50 buts et Ronaldo 46 en Liga 2011/12 ; Suárez 31 en 2013/14 ; Eusébio 9 en 1966 ; Pelé 4 buts et 6 passes en 1970 ; Maradona 5 et 5 en 1986 ; Ronaldo 8 en 2002.
- Limite : le xG vient d'un modèle appliqué à des matchs codés après coup.

## 2. FBref : vérifié sur quelques pages seulement

- Premières saisons : Liga, Serie A et Bundesliga 1988/89, Ligue des champions 1990/91, Premier League 1992/93, Ligue 1 1995/96, Pays-Bas et Portugal 2000/01.
- Par joueur : matchs, titularisations, minutes, buts, penaltys, passes. Fiches match par match pour certains joueurs au moins.
- Les mesures avancées ont été retirées le 20 janvier 2026.
- Passes décisives : présentes en Angleterre en 1993/94, avec des cases vides ailleurs. À mesurer championnat par championnat.
- Pas de fichier unique : il faut exporter les pages. Vérifier les conditions du site avant toute collecte automatique.

## 3. Transfermarkt (salimt/football-datasets) : vérifié, à ne pas utiliser seul

- 1 878 719 lignes, par joueur, saison et compétition.
- **Piège : la colonne `minutes_played` contient les minutes par but** (Messi 2011/12 : 65).
- **Joueurs retraités souvent absents** (Platini, Maradona, Cruyff, Van Basten). Part des buts de Premier League retrouvés : 59 % en 1998/99, 75 % en 2004/05.
- Utile pour compléter (postes, dates de naissance, coupes), pas pour classer.

## 4. Autres sources

| Source | Contenu | État |
|---|---|---|
| StatsBomb Open Data | Actions : matchs du Barça de Messi en Liga 2004/05-2020/21, Arsenal 2003/04, finales de C1, Mondiaux 1958 à 1990 | Liste vérifiée ; quelques matchs par compétition |
| schochastics/football-data | Résultats : Angleterre 1888, Italie et Espagne 1929, France 1933, Allemagne 1945 | Vérifié ; assez pour calculer un Elo |
| jfjelstul/worldcup | Compositions des Mondiaux depuis 1970, prix | Vérifié |
| martj42/international_results | Matchs et buteurs des sélections depuis 1872 | Déjà utilisé en partie |
| European Soccer Database (Kaggle) | Compositions avec positions, 11 pays, 2008/09-2015/16 | Non ouvert (Kaggle bloqué ici) |
| football-data de dcaribou | Une ligne par joueur et par match, début à confirmer | Non ouvert (hébergeur bloqué ici) |
| RSSSF | Points du Ballon d'Or de chaque édition, 1956-2009 | Page 1956 vérifiée |

## Ordre conseillé

1. 2011/12 à 2016/17 avec notre source : six saisons, et les Ballons d'Or 2012 à 2017.
2. Grands tournois depuis 1966, dans la page Analyse, à part des saisons.
3. 1995/96 à 2010/11 avec FBref, dans un classement séparé.

**Règle à trancher avant toute intégration** : « toutes les saisons ont le même modèle ». Elle tient presque pour l'étape 1 (Ligue des champions sans actions avant 2015, coupes partielles). Elle ne tient pas pour l'étape 3.
Autre point : le modèle actuel a appris sur 2013/14-2016/17 pour la valeur des actions, et le niveau part de 2014/15. Classer ces saisons demande de réapprendre sur d'autres années.
