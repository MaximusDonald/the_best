# Mérite ou vote

Choisis une saison, de 2017/18 à 2025/26 : l'application affiche le classement au mérite et le compare au Ballon d'Or.

## Lancer

Depuis la racine du dépôt, avec Python 3.12 ou plus récent :

```bash
pip install -r application/requirements.txt
uvicorn application.serveur.main:app --port 8000
```

Ou avec Docker :

```bash
docker build -t merite-ou-vote .
docker run -p 8000:8000 -v merite:/stockage merite-ou-vote
```

Puis ouvre http://localhost:8000. Lance un seul processus : la préparation est unique et partagée.

## Ce qui se passe quand on choisit une saison

1. Si la saison complète est déjà stockée, elle s'affiche tout de suite.
2. Sinon, le résumé (classement et votes) s'affiche, et la préparation démarre en arrière-plan.
3. La préparation exécute les notebooks 01, 02, 03 et 05. Les résultats sont donc ceux de la v1 figée.
4. À la fin, la page se met à jour seule.

Une seule préparation sert les neuf saisons, car le modèle apprend sur l'ensemble. Chaque étape finie est gardée
dans `stockage/` : après une panne, on reprend où on s'est arrêté. Si une source manque, la préparation s'arrête
et le dit, plutôt que de publier un résultat incomplet. Prévois environ 8 Go de mémoire (estimation, non mesurée).

## Éviter le calcul sur le serveur

Le notebook 05 produit `application.zip` sur Kaggle. Décompresse son contenu dans `application/web/donnees/` :
les neuf saisons sont alors complètes sans aucun téléchargement. Le dossier `application/web/` fonctionne aussi
seul, sans serveur, par exemple sur GitHub Pages.

## Organisation

- `serveur/moteur.py` : préparation en arrière-plan ; `serveur/main.py` : API
- `web/` : page, sans bibliothèque externe
- `web/donnees/postes.json` : classement par poste, produit par le notebook 06
- `trophees.py` : palmarès affiché sur les fiches (hors score)
- `resumes.py` : construit les résumés à partir des rapports de Kaggle

Pour Google Cloud : [deploiement/README.md](../deploiement/README.md).
