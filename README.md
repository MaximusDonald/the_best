# the_best

Projet personnel : classer les meilleurs footballeurs d'une saison selon leur
contribution mesurée, puis comparer ce classement aux votes du Ballon d'Or.

- [Règles et architecture](docs/architecture.md)
- [Analyse complète et pistes d'évolution](docs/analyse_complete.md)
- [Application « Mérite ou vote »](application/README.md)
- [Résultats de la v1](docs/resultats_v1.md)
- [Plan de la suite](docs/plan.md)
- [Axes d'amélioration](docs/v2.md)
- `notebooks/01_collecte_brute.ipynb` : collecte et contrôle de couverture
- `notebooks/02_traitement.ipynb` : liens entre sources et tables propres (entrée : dataset « brut »)
- `notebooks/03_socle_et_m2.ipynb` : buts attendus, enjeu des matchs, M2 et premier classement (entrée : dataset « traité », Internet activé)
- `notebooks/04_m1_et_score_final.ipynb` : M1 (impact collectif) et score final (entrées : dataset « traité » et sorties du notebook 03)
- `notebooks/05_votants_et_verdict.ipynb` : M3 (votants) et ouverture des saisons de test (mêmes entrées que le 04)
- `notebooks/06_postes.ipynb` : classement par poste et profil des joueurs (aucune entrée, Internet activé)
- `notebooks/07_source_opta.ipynb` : la v1 recalculée avec la source Opta, qui suit la saison en cours (aucune entrée, Internet activé)
- `calcul/saison.py` : le modèle de mérite, le même pour toutes les saisons ; met à jour la saison en cours (`python calcul/saison.py 2026`)
- `calcul/complements.py` : complète les feuilles de match incomplètes (minutes, postes, passes, xA) de la même façon pour toutes les saisons
- `calcul/toutes.py` : recalcule toutes les saisons, les votants et l'application (environ 1 h 30 et 3 Go de fichiers sources)
- `calcul/votants.py`, `calcul/publie.py` : modèle des votants, palmarès et fichiers de l'application
- `calcul/niveau.py` : niveau de chaque joueur, match après match, séparé du mérite
- `calcul/analyse.py` et `application/web/analyse.js` : analyse d'un joueur (saison, année civile ou carrière) et comparaison. Les chiffres de chaque match sont préparés d'avance dans `donnees/joueurs/` ; le navigateur additionne la période choisie, sans serveur
- `calcul/empreinte.py` : empreinte du modèle et des données ; si le modèle change, l'action GitHub refait les seize saisons
- `application/web/donnees/manifeste.json` : fichiers sources de chaque saison (taille, SHA-256, date de collecte)
- `calcul/actions.py` : valeur des passes et des conduites de balle, affichée dans les fiches, hors du score
- `archives/v1/`, `archives/v2/` : versions précédentes (branche `v2` pour la deuxième)
- `donnees/votes_ballon_dor.csv` : points officiels, éditions 2012 à 2026 sauf 2020 (2012 à 2015 : FIFA, en % des votes)

- `notebooks/08_passes_coupes.ipynb` : cherche les passes décisives des coupes et du Portugal dans la base Transfermarkt (entrée : dataset « player-scores »)

## Où vont les fichiers

| Quoi | Où |
|---|---|
| Code, documentation, rapports, résultats | ce dépôt |
| Données brutes | dataset Kaggle « brut » |
| Données traitées | dataset Kaggle « traité » |
| Modèles entraînés | Kaggle Models |

Aucun token ne doit être écrit dans un notebook ou dans ce dépôt.

## Lancer le notebook 01 sur Kaggle

1. Kaggle : *Create* > *New Notebook* > *File* > *Import Notebook*, puis choisir le fichier.
2. Dans les réglages du notebook, activer Internet. Aucun GPU n'est nécessaire.
3. Lancer *Save Version* > *Save & Run All* (quelques minutes à une demi-heure).
4. Lire `rapport/couverture.csv` et `rapport/journal.json` dans les sorties.
5. Depuis les sorties, créer le dataset « brut » (privé : les sources n'autorisent pas toutes la redistribution).

## Sources

Understat (via l'archive xGTables), Transfermarkt (dataset de dcaribou), résultats de sélections de martj42, StatsBomb (données ouvertes) pour les tournois passés, ESPN pour la phase finale du Mondial 2026.
Depuis la v2 : Opta (via pannadata, usage personnel, fichiers bruts non republiés) et ClubElo.
