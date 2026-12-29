# Mérite ou vote

Choisis une saison, de 2011/12 à 2026/27 : l'application affiche le classement au mérite et le compare au Ballon d'Or.

- `web/` : la page, sans bibliothèque externe et sans serveur. GitHub Pages la met en ligne.
- `web/donnees/` : résultats écrits par `calcul/toutes.py` (toutes les saisons) et `calcul/saison.py` (saison en cours).

Toutes les saisons suivent le même calcul. Pour l'essayer sur un ordinateur : `python -m http.server --directory application/web`.
