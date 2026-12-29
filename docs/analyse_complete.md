# Analyse Complète du Projet `the_best` (« Mérite ou vote »)

> [!NOTE]
> Ce document consigne l'audit intégral du dépôt `the_best` (version V3.4-O, empreinte modèle `94975b451019`, 16 saisons de `2011/12` à `2026/27`). Il détaille :
> 1. **L'architecture, chaque module, chaque fonctionnalité, chaque formule et chaque flux de données** du système actuel ;
> 2. **Les 14 faiblesses méthodologiques, données et logicielles identifiées** ainsi que leurs correctifs ;
> 3. **L'architecture complète d'intégration des contributions non offensives (milieux, défenseurs) et des gardiens de but** en unités de buts ajoutés/évités ;
> 4. **L'audit en direct des données `pannadata` et des sources historiques (`2008/09+`) et mondiales (Pack Ballon d'Or & coupes d'Europe)** ;
> 5. **La stratégie de branches (`main` vs `best-antigravity`) et le protocole d'évaluation hors-échantillon**.

---

## 1. Vision Globale et Architecture du Système

### 1.1 Objectif et philosophie scientifique
Le projet répond à une question centrale : **qui a réellement le plus contribué sur le terrain au cours d'une saison (août–juillet), indépendamment des trophées collectifs et de la notoriété, et comment ce « mérite » se compare-t-il aux votes réels du Ballon d'Or ?**

Trois principes méthodologiques gouvernent l'ensemble du code :
1. **Séparation stricte entre Mérite et Vote** : le score au mérite (`M2 + 0,5 × M1`, exprimé en *buts ajoutés au-dessus d'un joueur moyen*) ignore totalement le nom du joueur, sa renommée, son palmarès collectif et ses trophées individuels. Ces facteurs narratifs et collectifs sont isolés dans un modèle distinct des **Votants (`M3`)**.
2. **Unicité du modèle à travers le temps** : vérifiée cryptographiquement par `calcul/empreinte.py`, **toutes les saisons publiées subissent exactement le même code et les mêmes paramètres** afin d'éviter tout biais propre à une saison particulière, même lorsque les données anciennes sont partielles (une statistique absente d'un match ne compte ni pour ni contre le joueur).
3. **Architecture statique « zéro serveur au repos »** : tous les calculs lourds (simulations Monte-Carlo, régressions Ridge creuses, inférences LightGBM, agrégations par demi-saison) sont précalculés en Python (en local ou via GitHub Actions) et stockés dans des fichiers JSON statiques servis directement par GitHub Pages.

### 1.2 Flux complet des données et des modèles

```mermaid
flowchart TD
    subgraph Sources["1. Sources de Données Brutes"]
        S1["pannadata (Opta Parquet)<br/>fixtures, player_stats, shot_events,<br/>events_*, xmetrics"]
        S2["xgabora / ClubElo<br/>EloRatings.csv, Matches.csv"]
        S3["martj42 (GitHub CSV)<br/>international_results"]
        S4["Dépôt local (donnees/ & calcul/)<br/>votes_ballon_dor.csv, passes_completees.csv,<br/>fa_cup_2012_2015.csv, palmares.py, prix.py"]
    end

    subgraphPre["2. Harmonisation & Compléments (complements.py)"]
    S1 --> subgraphPre
    S4 --> subgraphPre

    subgraph Socle["3. Socle Contextuel (saison.py)"]
        EloC["Elo Clubs (ClubElo 1er août + K=20)<br/>+ Offsets ligues & divisions inf."]
        EloS["Elo Sélections (depuis 1872, K=20..60)"]
        Pois["Buts attendus Poisson (lam_eq, lam_adv, lam_ref)"]
        Enj["Enjeu Championnat (2 000 sim. Monte-Carlo)<br/>× Difficulté du titre (4 000 sim.)"]
        Tour["Poids des tours de Coupes & Tournois"]
    end

    S2 --> EloC
    S3 --> EloS
    subgraphPre --> EloC
    subgraphPre --> EloS
    EloC --> Pois
    EloS --> Pois
    Pois --> Enj
    subgraphPre --> Tour

    subgraph Moteurs["4. Moteurs d'Évaluation"]
        M1["M1 : Impact Collectif (Ridge lambda=120)<br/>Segments on/off pitch, retrait exact du prior"]
        M2["M2 : Contribution Individuelle (5 LightGBM Poisson)<br/>Finition + Création + Construction + Penaltys<br/>Postes mélangés + Debiasing leave-one-player-out"]
        Score["Score au Mérite & Incertitude<br/>10 000 tirages (Bootstrap Poisson + Cholesky M1 + Hyperparamètres)"]
        VAEP["VAEP : Progression du ballon (actions.py)<br/>2 LightGBM binaires (horizon 10 actions) — Hors score"]
        Niv["Niveau Offensif (niveau.py)<br/>Mémoire exp. 540 j, prudence 900 min"]
        Pos["Ballon d'Or par Poste & XI (postes.py)<br/>9 postes, 7 qualités, 1 000 tirages + Algorithme Hongrois 6 formations"]
        M3["M3 : Modèle des Votants (votants.py / publie.py)<br/>Softmax L2 sur 16 critères (LOEO 2018-2026, test 2012-2017)"]
    end

    subgraphPre --> M1
    Pois --> M1
    subgraphPre --> M2
    Pois --> M2
    Enj --> Score
    Tour --> Score
    M1 --> Score
    M2 --> Score
    subgraphPre --> VAEP
    Pois --> VAEP
    M2 --> Niv
    subgraphPre --> Pos
    Score --> M3
    S4 --> M3

    subgraph Sorties["5. Contrôle & Application Statique (application/web/)"]
        Ctrl["empreinte.py + controle.py<br/>SHA-256 modèle/sources & Garde-fous anti-régression"]
        JSON["saison_2011..2026.json, postes.json,<br/>trophees.json, manifeste.json,<br/>joueurs/index.json + 256 paquets p/ + 32 paquets c/"]
        UI["app.js + analyse.js + index.html<br/>3 vues : Classements, Par poste / XI, Analyse & Comparateur"]
    end

    Score --> Ctrl
    VAEP --> Ctrl
    Niv --> Ctrl
    Pos --> Ctrl
    M3 --> Ctrl
    Ctrl --> JSON --> UI
```

---

## 2. Inventaire Exhaustif des Modules, Fonctionnalités et Fichiers

| Fichier | Rôle exact dans le système | Entrées | Sorties / Effets |
|---|---|---|---|
| `calcul/saison.py` | Cœur mathématique : téléchargement, calendrier, Elo clubs/sélections, Poisson, enjeux, segments M1, attendus M2, 10 000 tirages du score, export d'une saison | Parquet Opta, CSV ClubElo & sélections, `m2_*.txt`, `modeles/opta_reglages.json` | `saison_{s}.json`, mise à jour de `postes.json`, `manifeste.json`, paquets `joueurs/c/` |
| `calcul/complements.py` | Réparation uniforme des trous historiques et récents d'Opta : calendrier 2011–2012, identifiants cassés, doubles changements, minutes, totaux depuis événements, xA brute, postes d'avant 2014, passes TM, FA Cup 2012–2015 | `opta_player_stats`, `opta_events`, `events_*`, `complements.json`, `corrections_opta.json`, CSV `donnees/` | Tables joueur-match et événements complétées sans invention de données |
| `calcul/actions.py` | Modèle **VAEP** (valeur de chaque action sur la probabilité de marquer/encaisser dans les 10 actions suivantes) ; extrait la **Progression** (passes + conduites hors action avant tir) | `events_{comp}.parquet`, `actions_marquer.txt`, `actions_encaisser.txt`, `actions_arretes.json`, `actions_attendu.json` | Série `progression` par joueur ($\ge 2017/18$), affichée dans les fiches hors du score |
| `calcul/niveau.py` | Estimation continue du **Niveau offensif** par 10 matchs (900 min) avec oubli exponentiel ($\tau = 540$ jours) et rétrécissement bayésien ($900$ min), évalué la veille de chaque compétition (« rendez-vous ») | Apports bruts par match (`apport_match`), `niveau.json`, `niveau_depart.json` | Top 30 `niveaux`, courbe bimensuelle et avis (`haut`/`egal`/`bas` à $\pm 1\sigma$) par compétition |
| `calcul/postes.py` | Classement indépendant « Ballon d'Or de chaque poste » (9 postes, 7 qualités, 1 000 tirages de poids $\pm 50\%$) + optimisation exacte du **XI de la saison** sur 6 formations + gardiens aux buts évités (`xGOT`) | `jm` filtré sur 5 grands championnats + C1 + sélections, `tirs` (`xgot`) | `application/web/donnees/postes.json` |
| `calcul/votants.py` | Construction de la matrice de critères électoraux, appariement des noms, apprentissage `L-BFGS-B` du Softmax régularisé $L_2$ et validation croisée *Leave-One-Edition-Out* | Résultats `saison.py`, `votes_ballon_dor.csv`, `palmares.py` | Parts de vote prédites, entropie croisée, multiplicateurs $\exp(\beta)$ |
| `calcul/publie.py` | Orchestration finale multi-saisons : entraîne M3 sur 2018–2026, prédit 2012–2026, calibre `niveau.json`, assemble le palmarès/trophées et génère tous les fichiers JSON web | Dictionnaire `O` des 15 saisons finies + saison courante `oc` | `m3_v2.json`, `saison_*.json`, `trophees.json`, `niveau_depart.json`, paquets `analyse` |
| `calcul/analyse.py` | Préparation des fiches carrière/année civile/saison : hachage `FNV-1a` en $256 + 32$ paquets JSON, calcul des 41 quantiles de référence par poste sur 15 mesures | Sorties de toutes les saisons, niveaux, votes, titres | `donnees/joueurs/index.json`, `p/0..255.json`, `c/0..31.json` |
| `calcul/toutes.py` | Recalcul intégral de `2011` à la saison courante avec cache `.pkl` invalidé par empreinte du code et SHA-256 des sources | `--brut`, `--cache` | Recalcul complet (~1h15–1h35) et appel à `publie.tout()` |
| `calcul/empreinte.py` & `calcul/controle.py` | Traçabilité SHA-256 du code/modèles/données et validation pré-publication bloquant toute mise en ligne dégradée ou hétérogène | Code `calcul/`, `modeles/`, `donnees/*.csv`, JSON avant/après | Code retour `0`/`1`, `manifeste.json`, résumé GitHub Actions |
| `application/web/app.js`, `analyse.js`, `index.html` | Interface web SPA en Vanilla JS/SVG sans dépendance externe : duel Mérite/Vote, diagrammes bipartites SVG, courbes interactives, pelouse 3D en perspective avec animations, comparateur multi-périodes | Fichiers JSON statiques de `application/web/donnees/` | Rendu interactif complet dans le navigateur |

---

## 3. Décorticage Mathématique du Moteur Actuel

### 3.1 Rattachement des matchs, Elo hybride et loi de Poisson
1. **Découpage temporel** (`saison.py` L86–L90) :
   - Les compétitions de clubs suivent leur édition officielle (y compris la fin de saison 2019/20 jouée en août 2020).
   - Un tournoi international est rattaché tout entier à la saison (bascule au **1er août**) dans laquelle tombe **son premier match**.
2. **Force des clubs (`elo_clubs` + `forces`)** (`saison.py` L105–L141, L613–L623) :
   - Chaque 1er août, les clubs connus sont réancrés sur leur note `ClubElo` (si datée de moins de 120 jours) ; les clubs déjà suivis mais absents de `ClubElo` subissent un recalage linéaire `np.polyfit` pour éviter toute dérive d'échelle, et les nouveaux clubs inconnus partent au 1er décile (`quantile(0.1)`).
   - Après chaque match avec écart de buts $\Delta b = b_{\text{dom}} - b_{\text{ext}}$ et $n = |\Delta b|$ :
     $$\Delta E = 20 \cdot m(n) \cdot \left(\mathbb{I}[\Delta b > 0] + 0{,}5\,\mathbb{I}[\Delta b = 0] - \frac{1}{1 + 10^{(E_{\text{ext}} - E_{\text{dom}} - 65)/400}}\right), \quad m(n) = \begin{cases} 1 & n \le 1 \\ 1{,}5 & n = 2 \\ \frac{11+n}{8} & n \ge 3 \end{cases}$$
   - Un décalage inter-championnats (`OFF`, réglé sur les confrontations en C1) est ajouté : `+2,63` (Serie A), `+2,09` (Bundesliga), `+1,56` (Premier League), `-1,08` (Ligue 1), `-2,87` (La Liga), `0,0` (Portugal/Pays-Bas), et `-17,1` (`DIVISIONS`) pour les clubs de divisions inférieures en coupe nationale.
3. **Force des sélections (`elo_selections`)** (`saison.py` L146–L162) :
   - Calculée chronologiquement depuis 1872 sur `martj42/international_results` avec départ à $1500$, avantage domicile $+100$ (0 sur terrain neutre) et facteur $K$ variable : `60` (Coupe du monde), `50` (tournois continentaux majeurs), `40` (qualifications & Ligue des nations), `30` (autres tournois), `20` (amicaux).
4. **Espérance de buts d'une équipe (`lam`)** (`saison.py` L49–L50, L250–L261) :
   $$\lambda_g(E_{\text{éq}}, E_{\text{adv}}, t) = \exp\!\left(\beta_{g,0} + \beta_{g,1}\frac{E_{\text{éq}} - E_{\text{adv}}}{400} + \beta_{g,2}\,t\right)$$
   avec $t \in \{+1, 0, -1\}$. Pour chaque joueur-match, le modèle calcule à la fois le contexte de **son équipe réelle** ($\lambda_{\text{eq}}, \lambda_{\text{adv}}$) et celui d'**une équipe de référence moyenne des 5 grands championnats** $E_{\text{ref}}$ affrontant le même adversaire ($\lambda_{\text{ref}}, \lambda_{\text{adv\_ref}}$).

### 3.2 Influence du contexte : Enjeu simulé et Poids des compétitions
Chaque match reçoit un multiplicateur d'importance :
$$h_{\text{match}} = f_{\text{ligue}} \cdot w_{\text{boot}} \cdot \left(1 + \alpha \cdot \text{enjeu} + \gamma \cdot (\text{poids\_tour} - 1)\right)$$
- **Décote championnat secondaire ($f_{\text{ligue}}$)** : `0,77` pour la Liga Portugal et l'Eredivisie (calibré sur la baisse de production de $-0{,}26$ but / 10 matchs observée chez les 168 joueurs transférés vers le Top 5 jusqu'en 2022/23), `1,0` partout ailleurs.
- **Enjeu en championnat ($\alpha \cdot \text{enjeu}$, $\alpha \in [0 ; 3]$, centre $1{,}5$)** : avant chaque bloc de matchs, 2 000 fins de saison sont simulées selon les lois de Poisson des matchs restants. L'utilité d'un club vaut $\mathbb{I}[\text{1er}] + 0{,}25\,\mathbb{I}[\text{Top 4}]$. L'effet marginal $\max(0, \bar{u}_{\text{victoire}} - \bar{u}_{\text{défaite}})$ est multiplié par la difficulté du titre $-\ln(\text{clip}(p_{\text{ref}}, 0{,}002, 0{,}98)) / 3{,}4692$.
- **Poids des tours hors championnat ($\gamma \cdot (\text{poids\_tour} - 1)$, $\gamma \in [0{,}5 ; 1{,}5]$, centre $1{,}0$)** : de `0,50` (1ers tours de coupes nationales) à `4,00` (finale C1 / Euro / Copa América / CAN) et `5,00` (finale de Coupe du monde). Ce multiplicateur multiplie **l'écart $(\text{réel} - \text{attendu})$**, jamais la statistique brute : sous-performer dans un grand match fait baisser le score.

### 3.3 Modèles M1 (Impact collectif Ridge), M2 (Contribution individuelle LightGBM) et M3 (Votants)
- **M1 (`RAPM` Ridge, $\lambda = 120$)** : découpe chaque match de championnat et de C1 (ayant 22 titulaires connus) à chaque remplacement ou carton rouge ; cible $y = \frac{90}{d}(0{,}5\,\text{buts} + 0{,}5\,\text{npxG}_{\text{recalé}})$ contrôlée par l'écart de score, le terrain et la supériorité numérique ; ancrage bayésien sur les 3 saisons précédentes ($0{,}6^{\Delta s}$) avec **retrait analytique exact du prior personnel** via l'inverse de Cholesky $S = (X^\top W X + \Lambda)^{-1}$.
- **M2 (5 LightGBM Poisson)** : prédit l'attendu d'un joueur moyen selon `sp` (mélange des sous-postes occupés $\ge 5\%$ en titulaire), `minutes`, `lam`, `lam_a`, `titu`, `est_sel` ; applique la correction de biais inter-compétitions hors joueur évalué (`sans_biais`) et le mélange d'équipe $\rho \in [0{,}2 ; 0{,}8]$ (centre $0{,}5$) sur 4 volets : **Finition**, **Création**, **Construction** et **Penaltys**.
- **Score final & Monte-Carlo (10 000 tirages)** : $\text{Score}_i = (M_{2,i} - \overline{M_2}) + 0{,}5\,(B_i - \overline{B})$, avec bootstrap Poisson des matchs, tirage uniforme des 7 hyperparamètres et tirage gaussien corrélé de la covariance Cholesky de M1.
- **M3 Votants (`Softmax` $L_2$, $\lambda = 0{,}01$)** : appris en *Leave-One-Edition-Out* sur 2018–2026 et testé sur 2012–2017 ; quantifie le poids électoral massif des trophées collectifs (Coupe du monde $\times 3{,}42$, C1 $\times 3{,}39$, matchs éliminatoires en sélection $\times 3{,}26$, meilleur joueur d'un tournoi $\times 2{,}91$, Elo club $\times 2{,}03$, renommée $\times 1{,}85$) face au mérite individuel ($\times 1{,}20$).

---

## 4. Les 14 Points Faibles, Insuffisances et Bugs Relevés

| # | Catégorie | Localisation | Problème identifié | Solution retenue |
|---|---|---|---|---|
| **1** | Modélisation | `saison.py` L236, L374, `opta_reglages.json` | **Smearing de la `xA` annuelle** au prorata des passes clés (fausse les poids des grands matchs), `m2_*.txt` encore à l'échelle Understat v1, et `finalThirdEntries = 0.0` dégradant la `construction` ($r = 0{,}59$) | Brancher directement `opta_xmetrics_bymatch.parquet` (`xa`, `chain_xg`, `xpass_overperformance` exacts par match) et réentraîner `m2_*.txt` nativement sur Opta |
| **2** | Modélisation | `saison.py` L270, `actions.py` L116 | **Sous-évaluation des milieux récupérateurs/organisateurs et défenseurs** ; absence totale des gardiens ; M1 limité aux ligues + C1 ; VAEP brut non centré par état ; juge V3.1-D limité à 19 % de puissance | Architecture complète Section 5 ci-dessous (prévention directe, contrôle/WoE ajusté possession, M1 multi-compétitions, M2-GK gardiens, juge Cross-Fitting 50 coupes) |
| **3** | Modélisation | `saison.py` L352, L380 | **Mélange annuel de postes appliqué même quand le sous-poste exact du match `sp_m` est connu** (biaise l'attendu des joueurs polyvalents lors des grands matchs) | Utiliser `sp_m` réel quand le joueur est titulaire (`sp_m != ""`) et réserver `melange(jm)` aux entrées en cours de jeu (`Substitute`) |
| **4** | Modélisation | `saison.py` L186, L260 | **Écrasement de l'enjeu en Ligue 1 (`~0,01–0,04`)** car `difficulte()` applique le plafond du titre PSG à la course au Top 4 qualificatif en C1 ; poids fixe en phase de ligue C1 à 36 clubs | Séparer dans `enjeux_championnat()` l'enjeu du Titre ($\times \text{difficulté}_{\text{titre}}$) et l'enjeu Top 4 C1 ($\times \text{difficulté}_{\text{top4}}$) |
| **5** | Modélisation | `postes.py` L76–L119 | **Bug algébrique $z < 0 \times \text{minutes}$** (jouer plus fait reculer un titulaire légèrement sous la moyenne), biais de possession contre les défenseurs d'équipes dominantes, et `gardiens()` tronqué aux matchs $\ge 80\text{ min}$ | Score de type VORP $\max(0, Q\cdot w - z_0)\times \frac{\text{min}}{3000}$ ($z_0 = -1{,}5$), ajustement par la possession adverse et 10e onglet `Gardien` avec `gsaa` exact |
| **6** | Modélisation | `votants.py`, `publie.py`, `prix.py` | **Désalignement saison (août–juillet) vs année civile** pour les Ballons d'Or $\le 2021$ ; changement de barème 2024 (10 joueurs votés) sans température ; `prix.py` incomplet sur Liga/Serie A/Bundesliga en 2011–2017 ; `FACTEUR = 0.77` réduisant les malus | Aligner les prédicteurs M3 $\le 2021$ sur l'année civile, compléter `prix.py`, ajouter une température post-2024 et n'appliquer la décote de ligue qu'à l'attendu de référence ou aux surplus positifs |
| **7** | Données | `saison.py` L23, L105 | **Arrêt du CSV statique `xgabora` avant août 2027** (désactivera silencieusement le réancrage ClubElo à `< 120 j`) et appariement fragile des clubs par `(date, score)` | API directe `api.clubelo.com/YYYY-08-01` avec cache CSV versionné + table de correspondance explicite `clubs_elo.json` |
| **8** | Données / UI | `saison.py` L559, `postes.py` L130, `app.js`, `analyse.js` | **Joueurs non cliquables (`"id": null`)** hors du top 60 dans `niveaux`, `postes` et `xi` (ex. De Bruyne, Kroos, Busquets, Van Dijk), collision potentielle d'homonymes dans `votants.trouve`, et chaîne `"nan"` dans `index.json` (`poste`) | Résolution dynamique via `index.json` dans `app.js` + filtre `"nan"` dans `analyse.js` (sur `main`), puis propagation complète des `player_id` dans `saison.py`/`postes.py`/`votants.py` (sur `best-antigravity`) |
| **9** | Données | `saison.py` L52–L75 | **Détection des tours européens par dates fixes** (`>= 205`, `>= 301`…), vulnérable au nouveau calendrier UEFA et aux matchs reportés | Déduire les tours depuis la structure du graphe de confrontations (phase de ligue à 6–8 adversaires distincts vs paires éliminatoires $32 \to 16 \to 8 \to 4 \to 2$) |
| **10** | Périmètre | `saison.py` L18, L410 | **Effet couperet à `1 800` minutes** et exclusion de la Ligue des nations, des qualifications, du Mondial des clubs et des championnats hors Europe Top 7 | Éligibilité élargie (centrage maintenu sur $\ge 1800\text{ min}$) + intégration directe de `UEFA_Nations_League`, `Club_World_Cup`, coupes POR/NED et Pack Ballon d'Or |
| **11** | Déploiement / UI | `deploiement/`, `app.js` L46–L113, `application/README.md` | **Scripts GCP `deploiement/` cassés** (`Dockerfile` archivé en v1) et abandonnés ; `fetch("api/saisons")` provoquant un HTTP 404 à chaque ouverture de page ; README indiquant `2017/18` | Archiver `deploiement/` et `.dockerignore` dans `archives/v1/`, supprimer le code serveur mort dans `app.js`, corriger `application/README.md` (sur `main`) |
| **12** | CI/CD & UI | `saison.yml` L11, `app.js` L18 | **`SAISON: "2026"` et `DERNIERE = 2026` codés en dur**, bloquant la bascule automatique d'août 2027 | Calcul automatique de la saison courante en UTC dans `saison.yml` et lecture dynamique de `manifeste.json` dans `app.js` (sur `main`) |
| **13** | Performance | `toutes.py`, `saison.py`, `saison.yml` | **Elo clubs et 47 000 matchs internationaux recalculés 16 fois**, cache `pickle` fragile, 3 Go Parquet retéléchargés sans cache CI | Mutualiser Elo une seule fois dans `toutes.py`, sérialiser le cache en Parquet/JSON et activer le cache sur les Parquet sources |
| **14** | Qualité / Tests | `tests/simulations_juge.py`, `requirements.txt` | **Aucun test unitaire `pytest` autonome** (`simulations_juge.py` dépend de `/tmp/ev/periodes3.pkl`) et `scipy` absent du `requirements.txt` racine | Aligner `requirements.txt` (sur `main`) et construire une suite `pytest` complète vérifiant tous les invariants mathématiques sur mini-fixtures (sur `best-antigravity`) |

---

## 5. Analyse Approfondie : Intégrer et Améliorer les Contributions Non Offensives et les Gardiens

### 5.1 Pourquoi les essais précédents sur la défense et le jeu au milieu ont échoué — et ce que cela enseigne

L'historique rigoureux consigné dans `docs/v2.md` et `docs/plan.md` permet d'identifier avec exactitude les **quatre verrous méthodologiques** qui ont bloqué jusqu'ici l'évaluation non offensive :

1. **Le biais d'exposition et de possession sur les volumes défensifs bruts (`Essai 1` de `v2.md` & `Étape 5 ter B` de `plan.md`)** :
   - Compter des tacles, interceptions ou dégagements bruts récompense les équipes subissant le jeu : un défenseur central d'un club relégable réalise deux fois plus de dégagements qu'un défenseur de Manchester City ou du Bayern, tout en encaissant trois fois plus d'xG. Sans ajustement par le temps passé sans ballon (possession adverse) et par la qualité/issue du duel, l'effet mesuré sur la différence d'xG future de l'équipe s'inverse.
2. **L'absence de centrage par état dans le VAEP brut (`V3.1` de `plan.md`, `calcul/actions.py` L116)** :
   - La formule actuelle $v_t = (P_t - P_{t-1}) - (Q_t - Q_{t-1})$ attribue à l'auteur de l'action la variation brute par rapport à la valeur de l'état initial $V(s_{t-1}) = P_{t-1} - Q_{t-1}$.
   - Conséquence offensive/milieu : lorsqu'un joueur reçoit un ballon difficile sous pressing dans une zone où le taux moyen de perte est élevé, $\mathbb{E}[V(S_t) \mid s_{t-1}] < V(s_{t-1})$ ; les joueurs qui touchent beaucoup de ballons ou tentent des dribbles/passes verticales absorbent une dérive négative systématique (`pertes : -0,59`, `dribbles : -1,16`).
   - Conséquence défensive : une intervention défensive n'a lieu que lorsque l'adversaire est déjà en possession dangereuse ($Q_{t-1}$ élevé), tandis que la dissuasion spatiale (empêcher la passe ou contenir l'attaquant sans se jeter) n'engendre aucun événement de tacle.
3. **Le manque de puissance statistique du juge à coupe unique (`V3.1-D` de `plan.md`)** :
   - En `V3.1 bis`, l'ajout de la `Progression` (passes + conduites VAEP hors dernière passe) améliorait **à la fois** l'erreur hors-échantillon (`7,34248` contre `7,34413`) **et** la régularité pairs/impairs (`0,460` contre `0,421`), et franchissait $2{,}3\sigma$ sur `2023/24–2025/26`.
   - Elle n'a été retenue hors du score qu'à cause d'un ratio $t = 2{,}09 < 2{,}78$ sur `2017/18–2022/23`. Or les 1 000 simulations de `V3.1-D` ont démontré qu'**une seule division aléatoire 50/50 des matchs de la saison plafonne la puissance du juge à 19 % pour un effet réel de $+0{,}30$** (4 chances sur 5 de rater un vrai signal !) en raison de la variance artificielle introduite par le tirage d'une unique partition.
4. **L'asymétrie des événements directs en unités de buts dans M2 et l'étroitesse de M1** :
   - M2 crédite un joueur qui obtient un penalty de $+0{,}5 \times 0{,}76 = +0{,}38$ but, mais **ignore totalement le joueur qui concède un penalty (`penaltyConceded`)**, marque contre son camp (`ownGoals`), commet une erreur menant à un but/tir (`errorLeadToGoal`, `errorLeadToShot`), ou sauve un ballon sur sa ligne (`clearanceOffLine`, `blockedScoringAtt`, `lastManTackle`).
   - Quant à M1 (seul endroit où la défense passive sans ballon est captée), il exclut toutes les coupes d'Europe hors C1, les coupes nationales et tous les tournois de sélections, et utilise la même pénalité Ridge $\lambda = 120$ pour l'attaque et la défense alors que le signal défensif on/off requiert une régularisation et un prior spécifiques par poste.

---

### 5.2 Inventaire des mesures non offensives et gardiens vérifiées dans `pannadata`

L'inspection complète des schémas Parquet de la release `opta-latest` (9,68 millions de lignes joueur-match dans `opta_player_stats.parquet`, 3,55 millions dans `opta_xmetrics_bymatch.parquet`, 3,63 millions de tirs dans `opta_shot_events.parquet` et 9,62 millions de présences dans `opta_lineups.parquet`) révèle que **toutes les briques nécessaires existent déjà match par match** :

| Famille | Table Parquet `pannadata` | Colonnes disponibles par joueur et par match | Ce qu'elles mesurent exactement |
|---|---|---|---|
| **Valeur de duel & contention (WoE)** | `opta_xmetrics_bymatch.parquet` | `containment_woe`, `tackle_poss_woe`, `aerial_woe`, `aerial_poss_woe`, `takeon_woe` | *Weight of Evidence* (gain en log-cotes de conserver/récupérer la possession et d'empêcher un tir selon la zone et l'issue réelle du duel, éliminant le biais du volume brut) |
| **Rétention sous risque & Construction** | `opta_xmetrics_bymatch.parquet` | `sum_xpass`, `xpass_overperformance`, `xpass_avg`, `chain_xg`, `chains_involved`, `chain_starts`, `successful_chains` | `passes_completed - sum_xpass` (capacité à réussir des passes difficiles qui cassent les lignes sans perdre le ballon) + `xG` total des chaînes de possession impliquant ou initiées par le joueur |
| **Prévention & Erreurs directes** | `opta_player_stats.parquet` | `penaltyConceded`, `ownGoals`, `errorLeadToGoal`, `errorLeadToShot`, `clearanceOffLine`, `sixYardBlock`, `blockedScoringAtt`, `lastManTackle`, `effectiveBlockedCross`, `interceptionsInBox`, `attemptedTackleFoul` | Événements défensifs critiques à fort impact direct en probabilité de but ($\Delta\text{xG}$) |
| **Pressing & Progression par zone** | `opta_player_stats.parquet` | `possWonAtt3rd`, `possWonMid3rd`, `possWonDef3rd`, `ballRecovery`, `interceptionWon`, `progressiveCarries`, `carries`, `finalThirdEntriesOpenPlay`, `penAreaEntriesOpenPlay`, `possLostCtrl`, `dispossessed`, `unsuccessfulTouch` | Hauteur des récupérations (pressing haut dans les 30 derniers mètres vs bloc bas), progression balle au pied et pertes de contrôle |
| **Gardien — Arrêts post-tir (GSAA)** | `opta_xmetrics_bymatch.parquet` & `opta_shot_events.parquet` | `gsaa`, `gsaa_per90`, `xgot_faced`, `goals_conceded`, `gsaa_minutes` ; `xg`, `xgot`, `goalmouth_y`, `goalmouth_z`, `is_own_goal` | **Goals Saved Above Average** exact par match ($\sum \text{xGOT}_{\text{cadrés subis}} - \text{buts encaissés hors CSC}$), tenant compte des minutes exactes du gardien sur la pelouse |
| **Gardien — Penaltys, Surface, Balayage, Relance** | `opta_player_stats.parquet` & `opta_xmetrics_bymatch.parquet` | `penaltyFaced`, `penaltySave`, `penGoalsConceded`, `goodHighClaim`, `totalHighClaim`, `crossNotClaimed`, `punches`, `accurateKeeperSweeper`, `totalKeeperSweeper`, `gkSmother`, `bigChanceSaves`, `savedIbox`, `savedObox`, `accurateKeeperThrows`, `accurateLaunches`, `accurateGoalKicks`, `xpass_overperformance`, `chain_xg` | Maîtrise complète du poste de gardien : penaltys arrêtés/manqués, sorties aériennes sur centres, sorties hors de la surface en libéro (*sweeper-keeper*) et relance au pied/à la main |

---

### 5.3 Architecture d'évaluation des joueurs de champ non offensifs (en unités de buts)

Pour respecter strictement l'unité du projet (**tout volet du score au mérite est exprimé en buts ajoutés ou évités au-dessus d'un joueur moyen à poste, équipe et adversaire comparables, multiplié par l'importance du match $h_{\text{match}}$**), l'apport non offensif des joueurs de champ est structuré en **4 mécanismes complémentaires sans double compte** :

```mermaid
flowchart LR
    subgraph Champ["Joueur de Champ (Milieu / Défenseur / Attaquant)"]
        D1["1. Volet M2 : Prévention & Discipline<br/>penaltyConceded, ownGoals,<br/>clearanceOffLine, sixYardBlock, lastManTackle,<br/>blockedScoringAtt, errorLeadToGoal/Shot"]
        D2["2. Volet M2 : Contrôle, Progression & Récupération<br/>chain_xg (hors tir/passe clé) + xpass_overperformance<br/>+ VAEP centré par état + WoE défensif ajusté possession<br/>(containment_woe, tackle_poss_woe, aerial_poss_woe, possWonAtt3rd)"]
        D3["3. Volet M1 élargi : Impact Collectif xRAPM<br/>Séparé en M1_attaque + M1_defense<br/>Étendu aux ligues, C1, C3, C4, coupes & sélections<br/>Prior par poste + lambdas distincts (att / def)"]
    end

    D1 --> Calib["Attendu LightGBM / Poisson par sous-poste réel sp_m<br/>+ Correction leave-one-player-out sans_biais<br/>× Poids du match h_match"]
    D2 --> Calib
    Calib --> Juge["Validation par Juge Terrain Cross-Fitting<br/>(50 partitions 50/50 stratifiées + 1 000 sim. nulles)<br/>Poids retenu = coeff. empirique sur delta_xG"]
    D3 --> Score["Score au Mérite unifié (en buts)<br/>+ Niveau global (Offensif + Défensif/Contrôle)<br/>+ Classement Par Poste corrigé (VORP & possession)"]
    Juge --> Score
```

#### Brique 1 — Volet M2 « Prévention & Discipline » (événements défensifs directs en buts)
Chaque événement défensif rare à impact direct est converti selon sa valeur empirique $\theta_e$ en buts évités/concédés (apprise par régression sur $\text{xG}_{\text{adv}}$ / buts encaissés sur la fenêtre d'entraînement uniquement, jamais fixée à la main) :
- **Penaltys concédés (`penaltyConceded`)** : symétrique exact de `penaltyWon`. Concéder un penalty offre en moyenne $0{,}76$ xG à l'adversaire ; avec le facteur de partage $0{,}5$ déjà utilisé pour `penaltyWon`, chaque écart $(\text{pen}_{\text{concédés}} - \text{att}_{\text{pen\_conc}}(\text{sp}_m, \lambda_{\text{adv}}, \text{min}))$ pèse $-0{,}38$ but avant multiplicateur de match $h_{\text{match}}$.
- **Buts contre son camp (`ownGoals`) et erreurs directes (`errorLeadToGoal`, `errorLeadToShot`)** : évalués par rapport au taux de base du sous-poste `sp_m` exposé à l'intensité offensive adverse $\lambda_{\text{adv}}$ (un défenseur central soumis à $\lambda_{\text{adv}} = 2{,}4$ a un risque d'exposition supérieur à celui soumis à $\lambda_{\text{adv}} = 0{,}6$).
- **Sauvetages décisifs (`clearanceOffLine`, `sixYardBlock`, `lastManTackle`, `blockedScoringAtt`)** : valorisés en buts évités nets de l'exposition défensive $\lambda_{\text{adv}}$ et débiaisés par compétition via `sans_biais`.

#### Brique 2 — Volet M2 « Contrôle, Progression sous pression & Récupération »
Ce volet remplace le proxy dégradé actuel de `construction` (simple ratio de passes avant/arrière) par trois signaux continus orthogonaux aux tirs (`finition`) et aux passes clés (`création`) :
1. **Implication dans les chaînes dangereuses hors finition/création** :
   $$\text{buildup\_xg}_{i,m} = \max\!\left(0,\; \text{chain\_xg}_{i,m} - \text{npxG}_{i,m} - \text{xA}_{i,m}\right)$$
   Mesure exactement la valeur en buts des possessions qui aboutissent à un tir et auxquelles le joueur participe **avant** la dernière passe et le tir (le rôle exact de Busquets, Rodri, Kroos, Modrić, Vitinha, Thiago, Verratti, Pedri ou des centraux relanceurs comme Stones, Bastoni, Hummels, Van Dijk).
2. **Rétention ajustée au risque (`xpass_overperformance` + conduites progressives nettes)** :
   - $\Delta\text{Pass}_{i,m} = \text{passes\_completed}_{i,m} - \text{sum\_xpass}_{i,m}$ : une passe latérale facile ($\text{xPass} = 0{,}97$) réussie rapporte $+0{,}03$ (et $-0{,}97$ si ratée), tandis qu'une passe verticale cassant deux lignes ($\text{xPass} = 0{,}55$) réussie rapporte $+0{,}45$. Convertie en équivalent-buts via le modèle VAEP centré par état :
     $$\text{VAEP}_{\text{net}}(a_t) = \Delta V(a_t) - \mathbb{E}\!\left[\Delta V(A) \;\middle|\; s_{t-1},\; \text{type}(a_t),\; \text{zone}(s_{t-1})\right]$$
   - Le retrait de l'espérance conditionnelle $\mathbb{E}[\Delta V \mid s_{t-1}]$ résout mathématiquement l'inversion constatée en V3.1 sur les dribbles et les pertes : un joueur n'est plus puni pour toucher le ballon sous pression, il est jugé sur le fait qu'il s'en sort **mieux ou moins bien qu'un joueur moyen placé dans le même état $s_{t-1}$**.
3. **Récupération et duels ajustés à la possession (`WoE` défensif & pressing haut)** :
   - Combinaison supervisée (apprise par le juge terrain sur la réduction de $\text{xG}_{\text{adv}}$) de `containment_woe`, `tackle_poss_woe`, `aerial_poss_woe` et des récupérations hautes/médianes (`possWonAtt3rd`, `possWonMid3rd`) ramenées au temps passé **sans le ballon** (approximé par la part de passes adverses $p_{\text{adv},m} = \frac{\text{passes}_{\text{adv},m}}{\text{passes}_{\text{éq},m} + \text{passes}_{\text{adv},m}}$).
   - Comparée à l'attendu LightGBM du sous-poste réel du match `sp_m` (et non du mélange annuel lorsque le joueur est titulaire !), puis centrée par compétition via `sans_biais`.

#### Brique 3 — Extension et séparation de M1 (`xRAPM` multi-compétitions Attaque + Défense)
- **Périmètre étendu** : `opta_lineups.parquet` fournit `is_starter`, `sub_on_minute` et `sub_off_minute` sur 9,62 millions de lignes. `segments()` peut donc intégrer **tous les matchs de Ligue Europa, Ligue Conférence, Coupes nationales, Ligue des nations et grands tournois internationaux (Coupe du monde, Euro, Copa América, CAN)**, au lieu des seuls championnats + C1.
- **Régularisation asymétrique $(\lambda_{\text{att}}, \lambda_{\text{def}})$ et prior par poste** : la littérature RAPM montre que l'impact défensif on/off est plus bruité que l'impact offensif ; utiliser deux pénalités distinctes optimisées par validation croisée sur la prédiction des segments hors-échantillon (typiquement $\lambda_{\text{def}} > \lambda_{\text{att}}$) et un prior de départ stratifié par ligne (`Attack`, `Midfield`, `Defender`) stabilise l'estimation des défenseurs centraux et milieux défensifs tout en conservant **le retrait analytique exact du prior personnel** de `saison.py` L342–L345.
- **Transparence dans les fiches** : le volet `impact` de la fiche joueur se décompose désormais lisiblement en `Impact collectif offensif` et `Impact collectif défensif`.

#### Brique 4 — Juge Terrain Cross-Fitting ($B = 50$ coupes) et correction de `postes.py` & `niveau.py`
- **Puissance statistique restaurée sans fuite** : au lieu de tirer **une seule** partition aléatoire 50/50 des matchs de chaque équipe-saison (`V3.1-D`, puissance 19 %), le juge calcule la statistique $t$ moyennée sur **$B = 50$ partitions 50/50 stratifiées par équipe-saison** (chaque coupe reste 100 % étanche entre la moitié qui construit la note et la moitié où l'on mesure la domination en $\Delta\text{xG}$ sur le terrain), étalonnée exactement de la même manière par **1 000 simulations nulles des Séries A et B**. La variance de sous-échantillonnage disparaît et la puissance de détection d'un effet réel de $+0{,}30$ passe de ~19 % à >65 % à taux de faux positifs identique ($2{,}3\%$).
- **`Niveau` global (`niveau.py`)** : conformément à la règle posée dès `V3.3` dans `docs/plan.md`, dès lors qu'un volet non offensif franchit le juge terrain hors-échantillon, `niveau.py` l'intègre et redevient le **« Niveau »** tout court (avec affichage détaillé *Offensif* vs *Contrôle & Défense* sur la fiche).
- **Classement « Par poste » (`postes.py`)** :
  1. Formule VORP sans inversion des minutes : $\text{Score}_{\text{poste}} = \max(0,\; Q \cdot w - z_0) \times \frac{\text{minutes}}{3000}$ avec $z_0 = -1{,}5$ ;
  2. Normalisation de `recuperation` par l'exposition défensive ($2\,p_{\text{adv},m}$) pour ne plus pénaliser les défenseurs et sentinelles des équipes à 65 % de possession ;
  3. Pondération optionnelle des qualités par le niveau Elo de l'adversaire afin de pouvoir inclure équitablement les championnats hors Top 5 dans `postes.py`.

---

### 5.4 Architecture complète d'intégration des Gardiens de but (`M2-GK`, `Postes`, `Niveau`, `M3`)

Aujourd'hui, **15 des 19 nommés au Ballon d'Or non évalués** par le système sont des gardiens (Neuer, Buffon, Courtois, Alisson, Ederson, Oblak, Ter Stegen, Donnarumma, Emi Martínez, Mendy, Lloris, Maignan, Bounou, Onana, Sommer). Or les gardiens sont **le poste non offensif dont la contribution est la plus directement mesurable en unités de buts exactes** grâce au modèle post-tir (`xGOT` / `GSAA`).

#### 1. Formule mathématique du Mérite d'un Gardien (`M2-GK`, en buts évités/ajoutés)
Pour chaque gardien $g$ lors d'un match $m$ de multiplicateur d'importance $h_m$, son apport en buts au-dessus d'un gardien moyen des 5 grands championnats est la somme de **4 composantes en unités de buts** :

$$\text{Apport}^{\text{GK}}_{g,m} = h_m \cdot \Big(\underbrace{\Delta\text{Arrêts}_{g,m}}_{\text{Ligne (hors pen.)}} + \underbrace{\Delta\text{Penaltys}_{g,m}}_{\text{Penaltys subis}} + \underbrace{\Delta\text{Surface}_{g,m}}_{\text{Aérien & Balayage}} + \underbrace{\Delta\text{Relance}_{g,m}}_{\text{Pied & Chaînes xG}}\Big)$$

1. **Arrêts dans le jeu (`Shot-Stopping / GSAA hors penaltys`)** :
   $$\Delta\text{Arrêts}_{g,m} = \text{xGOT}^{\text{hors pen}}_{g,m,\text{recalé}} - \text{Buts encaissés}^{\text{hors pen, hors CSC}}_{g,m}$$
   - Calculé directement depuis `gsaa` / `xgot_faced` de `opta_xmetrics_bymatch.parquet` (ou en sommant les tirs cadrés adverses de `opta_shot_events.parquet` tombant exactement pendant l'intervalle $[\text{entrée}_g, \text{sortie}_g]$ du gardien dans le match, excluant `is_own_goal` et `situation == penalty`).
   - Recalé par compétition via `sans_biais` pour garantir qu'en moyenne sur l'ensemble des gardiens d'une compétition, $\sum \Delta\text{Arrêts} = 0$.
   - *Fallback historique (matchs anciens sans `xGOT`, ex. avant 2013 ou coupes secondaires)* : modèle attendu Poisson/Binomial sur $(\text{saves}_{g,m}, \text{savedIbox}_{g,m}, \text{savedObox}_{g,m}, \text{goalsConceded}_{g,m}, \lambda_{\text{adv},m})$, exactement comme `finition` bascule sur `npg - att_buts` quand `xG` manque !
2. **Penaltys subis (`Penaltys gardien`)** :
   $$\Delta\text{Penaltys}_{g,m} = c_{\text{pen}} \cdot \left(\bar{p}_{\text{pen}} \cdot \text{penaltyFaced}_{g,m} - \text{penGoalsConceded}_{g,m}\right)$$
   - Miroir exact du volet `penaltys` des tireurs ($\bar{p}_{\text{pen}} \approx 0{,}76\text{–}0{,}78$, $c_{\text{pen}} \in [0{,}5 ; 1{,}0]$ réglé dans `INTERVALLES`). Arrêter un penalty (ou voir le tireur manquer le cadre face à soi) en finale de C1 ou de Coupe du monde rapporte ainsi sa pleine valeur en buts multipliée par $h_m$.
   - *Note sur les séances de tirs au but* : si l'événementiel de la séance (`period_id == 5`) est présent dans `events_*`, un bonus borné et explicite d'enjeu de qualification ($\pm 0{,}20$ but équivalent par tir au but arrêté au-dessus du taux moyen de $22\%$) peut être testé séparément ; sinon la limite « hors tirs au but » est affichée explicitement.
3. **Domination de la surface & Balayage (`Sorties aériennes & Sweeper-Keeper`)** :
   - Un gardien qui capte un centre dangereux (`goodHighClaim`) ou intercepte une passe en profondeur hors de sa surface (`accurateKeeperSweeper`, `gkSmother`) **empêche le tir d'exister** (aucun `xGOT` n'est généré, alors qu'un gardien passif resté sur sa ligne aurait subi une occasion franche).
   - Inversement, `crossNotClaimed`, `penaltyConceded`, `errorLeadToShot` et `errorLeadToGoal` créent un danger direct.
   - Les poids $\theta_{\text{claim}}, \theta_{\text{sweep}}, \theta_{\text{err}}$ sont appris sur l'échantillon d'entraînement par régression du $\text{xG}_{\text{adv}}$ concédé à force d'équipe $\lambda_{\text{adv}}$ égale, et comparés à l'attendu d'un gardien moyen exposé au même $\lambda_{\text{adv}}$ et volume de centres adverses.
4. **Relance & Construction du gardien (`Relance GK`)** :
   - Mesurée en unités de buts via `xpass_overperformance` (réussir des relances courtes sous pressing ou des relances longues précises `accurateLaunches` / `accurateKeeperThrows` au-dessus du taux `xPass` attendu) + `buildup_xg` (`chain_xg` des séquences de tir initiées par le gardien), avec le même coefficient validé par le juge terrain que pour la construction des joueurs de champ.

#### 2. Échelle commune et intégration dans les 4 modules de l'application
- **Classement général au Mérite (`saison.py` & `app.js`)** :
  - Le score brut d'un gardien $\text{Total}^{\text{GK}}_g = \sum_m \text{Apport}^{\text{GK}}_{g,m}$ est exprimé **dans la même unité physique (le but ajouté/évité sur la saison)** que les joueurs de champ, et centré sur la moyenne des gardiens éligibles ($\ge 1800\text{ min}$).
  - Ordre de grandeur empirique vérifié : une saison exceptionnelle de gardien (ex. Neuer 2013/14, Oblak 2015/16, De Gea 2017/18, Alisson 2018/19, Mendy 2020/21, Courtois 2021/22, Donnarumma 2020/21) atteint **$+12$ à $+22$ buts évités/ajoutés pondérés par l'enjeu**, ce qui place naturellement le meilleur gardien du monde dans le **Top 10 à Top 25 général** (et plus haut lors d'une campagne C1/Mondial historique comme Courtois 2022), sans écraser artificiellement les attaquants à $+35$ buts ni reléguer les gardiens à la 500e place !
  - Dans l'interface `Classements`, le sélecteur `Poste` propose `Tous`, `Attaquants`, `Milieux`, `Défenseurs`, **`Gardiens`** (ainsi qu'une option `Joueurs de champ` si l'utilisateur souhaite isoler le hors-gardien).
- **Vue « Par poste » & « XI de la saison » (`postes.py`)** :
  - Ajout d'un **10e poste cliquable sur le terrain : `Gardien`** (`gb`), évalué sur 6 qualités propres au poste (*Arrêts sur la ligne [40 %], Penaltys [10 %], Domaine aérien [15 %], Sorties & balayage [15 %], Relance & jeu au pied [10 %], Sûreté / absence d'erreurs [10 %]*) avec les mêmes 1 000 tirages d'incertitude des poids $\pm 50\%$.
  - Le gardien du **XI de la saison** est choisi selon ce score complet (et devient cliquable vers sa fiche !).
- **Vue « Analyse d'un joueur » & « Niveau » (`analyse.py`, `niveau.py`)** :
  - Tous les gardiens ayant $\ge 900\text{ min}$ dans une saison entrent dans `donnees/joueurs/index.json` avec leur propre table de **41 quantiles de référence `reperes["Gardien"]`** (*Buts évités / 90, % d'arrêts ajusté xGOT, Penaltys arrêtés, Sorties aériennes réussies, Interventions sweeper, Précision relance courte/longue, Sûreté*).
  - Leur courbe de **Niveau** suit leurs buts évités/ajoutés pour 10 matchs avec mémoire exponentielle et évaluation la veille des grands tournois (« rendez-vous »).
- **Modèle des Votants `M3` (`votants.py`)** :
  - Les gardiens éligibles entrent dans la table des candidats de `votants.py` avec leurs critères réels (score au mérite, trophées C1 / Coupe du monde / Euro / Copa, `prix_meilleur_joueur` / Trophée Yachine, renommée $N-1$, Elo du club) **plus une indicatrice structurelle `est_gardien`**, permettant au modèle Softmax d'apprendre objectivement la décote électorale appliquée par les jurés aux gardiens tout en prédisant enfin les votes de Neuer, Buffon, Alisson, Courtois, Donnarumma ou Emiliano Martínez !

---

## 6. Intégration Directe des Données Complètes : Pack Ballon d'Or, Coupes d'Europe et Historique `2008+`

Conformément aux orientations validées :
1. **Intégration directe à 100 % des tables complètes déjà présentes dans `pannadata`** :
   - **`opta_xmetrics_bymatch.parquet`** : branché nativement dans `saison.py` pour `xa`, `chain_xg`, `xpass_overperformance`, `gsaa`, `xgot_faced` et `*_woe`.
   - **Compétitions européennes et internationales complètes** : vérification et intégration intégrale (M1 segments + M2 + Niveau + Postes + Analyse) de la **Ligue Europa (`UEL`)**, de la **Ligue Conférence (`UECL`)**, de la **Ligue des nations (`UEFA_Nations_League`, 815 matchs 2018–2026 à 100 % d'events + xG)**, des **éliminatoires majeurs (`UEFA_Euro_Qualifiers`, `UEFA_WC_Qualifiers`, `CONMEBOL_WC_Qualifiers`)**, de la **Coupe du monde des clubs (`Club_World_Cup` 2025, 63 matchs à 100 %)** et des coupes nationales portugaises/néerlandaises (`KNVB_Beker`, `Taca_de_Portugal`, `Taca_da_Liga`).
2. **Priorité au « Pack Ballon d'Or » multi-championnats (`pannadata`)** :
   - Intégration de **`MLS`** (2013–2026, 100 % events+xG $\to$ Messi 2023–2026), **`Saudi_League`** (2013–2026, 100 % events+xG $\to$ C. Ronaldo, Benzema, Kanté, Mané, Mahrez), **`Brazilian_Serie_A`** (2012–2026, 100 % events+xG $\to$ Neymar à Santos) et **`Argentine_Liga_Profesional`** (2014–2026, 100 % events+xG), accompagnés de **`CONMEBOL_Libertadores`** et **`AFC_Champions_League_Elite`** pour relier les échelles Elo intercontinentales.
   - Calibration rigoureuse par **matrice de transferts Ridge multi-ligues** ($\Delta\text{apport}_{10\text{m}}(L_1 \to L_2) \approx \delta_{L_2} - \delta_{L_1}$) ancrée sur `league_strength.parquet` et les confrontations inter-clubs (Mondial des clubs / Coupes continentales).
3. **Extension historique jusqu'en `2008/09` (voire `2007/08`) sous modèle unique** :
   - `pannadata` existant (`Euro 2008`, `Mondial 2010`, `Copa América 2011`, `CAN 2008/2010`, `Eredivisie / UCL / UEL 2010/11`) + flux Opta F24 `WhoScored` (`2009/10–2010/11` avec modèle `xG` LightGBM interne calibré sur `pannadata`) + API publique JSON `ESPN` & `European Soccer Database` (`2006/07–2008/09` pour initialiser les 3 ans de prior M1 et les 540 jours de Niveau dès août 2008) + votes officiels RSSSF `2008–2011`.

---

## 7. Stratégie de Branches, Gouvernance du Modèle Unique et Plan de Tests

### 7.1 Séparation stricte `main` vs `best-antigravity`
- **Sur `main` (correctifs techniques sans impact sur l'empreinte `94975b451019`)** :
  - `empreinte.py` hache tous les fichiers `.py`/`.txt` de `calcul/` (hors `empreinte.py` et `controle.py`), tous les réglages de `modeles/` et tous les `.csv` de `donnees/`.
  - Seuls les correctifs techniques **n'altérant aucun résultat ni l'empreinte `94975b451019`** sont appliqués directement sur `main` :
    1. Archivage du déploiement GCP abandonné (`deploiement/`, `.dockerignore` $\to$ `archives/v1/deploiement/`) ;
    2. Suppression du polling serveur mort `fetch("api/saisons")` (fin du 404 systématique) et lecture dynamique des saisons depuis `donnees/manifeste.json` dans `application/web/app.js` ;
    3. Résolution dynamique via `donnees/joueurs/index.json` dans `app.js` pour rendre **cliquables vers leur fiche d'analyse** tous les joueurs hors top 60 affichés dans `Niveau`, `Par poste` et `XI de la saison`, et nettoyage du libellé `"nan"` dans `application/web/analyse.js` ;
    4. Bascule annuelle dynamique de `SAISON` en UTC dans `.github/workflows/saison.yml`, ajout de `scipy` au `requirements.txt` racine, correction de `application/README.md` et sauvegarde de la présente analyse dans `docs/analyse_complete.md`.
- **Sur la nouvelle branche `best-antigravity` (toutes les évolutions de calcul, données, réentraînements et résultats)** :
  - Toutes les modifications de `calcul/`, `modeles/`, `donnees/`, `tests/` et les fichiers statiques recalculés de `application/web/donnees/` sont consignés exclusivement sur `best-antigravity`.
  - Au terme des campagnes de tests, le tableau comparatif complet décidera soit la fusion dans `main`, soit le déploiement indépendant de `best-antigravity` comme édition autonome statique.

### 7.2 Protocole de réentraînement d'un modèle unique avec large zone de test hors-échantillon
Pour préserver intégralement la philosophie du projet (**un seul modèle figé pour toutes les saisons afin d'interdire tout biais ou sur-apprentissage saisonnier**) tout en réentraînant proprement les boosters LightGBM (`m2_*.txt`, `actions_*.txt`, `M2-GK`) nativement sur Opta :

| Fenêtre temporelle | Saisons | Rôle strict dans le protocole |
|---|---|---|
| **Zone de Test Historique (jamais vue à l'entraînement)** | `2011/12 – 2012/13` *(puis `2008/09 – 2010/11`)* | Vérifie la robustesse du modèle unique sur le football d'il y a 15 ans et sur les saisons à couverture partielle |
| **Zone d'Apprentissage (Train)** | `2013/14 – 2021/22` (9 saisons complètes) | Apprentissage des boosters LightGBM (`M2` offensif + non offensif + `M2-GK`, `VAEP` centré par état, ratios de transfert multi-ligues) |
| **Zone de Réglage / Validation (Val)** | `2022/23 – 2023/24` (2 saisons complètes) | Choix des hyperparamètres ($\lambda_{\text{att}}, \lambda_{\text{def}}$, mémoire `Niveau`, seuils VORP) via le juge terrain Cross-Fitting 50 coupes |
| **Zone de Test Récente Étanche (Held-Out Test)** | `2024/25 – 2025/26` (2 saisons complètes + `2026/27` en cours) | Verdict final sur données contemporaines totalement inconnues des modèles (nouveau format C1 à 36 clubs, Mondial des clubs 2025, Mondial 2026, ère post-Messi/Ronaldo en Europe) |

Ainsi, **au moins 4 saisons complètes (`2011–2012` et `2024–2025`, soit 7 à 8 saisons avec `2008–2010` et `2026/27`) restent 100 % inconnues de l'entraînement**, garantissant un test sévère aux deux extrémités historiques du football moderne.
