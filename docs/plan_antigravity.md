# Plan de Revue, Tests et Corrections — Branche `best-antigravity`

> [!NOTE]
> Règles pré-enregistrées sur la branche `best-antigravity`. Aucun changement de formule, de source ou de modèle n'est conservé s'il échoue aux critères statistiques fixés ci-dessous avant l'exécution. Les résultats de cette branche restent isolés de `main` jusqu'à décision finale de fusion ou de déploiement indépendant.

---

## 1. Découpage Temporel Strict (Modèle Unique Sans Biais de Saison)

Pour conserver la garantie **un seul modèle pour toutes les saisons** tout en réentraînant proprement les modèles nativement sur Opta :

| Zone | Saisons | Usage strict |
|---|---|---|
| **Test Historique Étanche** | `2011/12 – 2012/13` *(puis `2008/09 – 2010/11`)* | Évaluation aveugle de la robustesse sur le passé lointain et les données partielles |
| **Apprentissage (Train)** | `2013/14 – 2021/22` (9 saisons) | Entraînement des boosters LightGBM (`M2`, `M2-GK`, `VAEP` centré par état), poids des événements défensifs directs et matrice des transferts inter-ligues |
| **Validation (Val)** | `2022/23 – 2023/24` (2 saisons) | Réglage des hyperparamètres ($\lambda_{\text{att}}, \lambda_{\text{def}}$, $z_0$ VORP, mémoire `Niveau`, température M3 post-2024) |
| **Test Récent Étanche (Held-Out)** | `2024/25 – 2025/26` (+ `2026/27` en cours) | Verdict final hors-échantillon (jamais vu à l'entraînement ni au réglage) |

---

## 2. Chantiers de Validation et Critères d'Acceptation

### [ ] AG-1 : Données Opta exactes par match & Compétitions européennes/internationales
- **Modifications prévues** (`calcul/saison.py`, `calcul/complements.py`) :
  - Remplacer le smearing annuel de `opta_xmetrics.parquet` par la lecture directe de **`opta_xmetrics_bymatch.parquet`** (`xa`, `chain_xg`, `xpass_overperformance`, `gsaa`, `xgot_faced`, `*_woe`).
  - Utiliser `sp_m` réel quand le joueur est titulaire (`sp_m != ""`) et réserver `melange(jm)` aux remplaçants.
  - Intégrer directement **`UEFA_Nations_League`**, **`Club_World_Cup`**, les qualifications (`UEFA_Euro_Qualifiers`, `UEFA_WC_Qualifiers`, `CONMEBOL_WC_Qualifiers`) et les coupes POR/NED (`KNVB_Beker`, `Taca_de_Portugal`, `Taca_da_Liga`), et vérifier la couverture complète de **`UEL` / `UECL`**.
  - Remplacer la détection des tours européens par dates fixes par une déduction structurelle (graphe de confrontations + nombre d'équipes), et remplacer le CSV statique `xgabora` par `api.clubelo.com` avec cache CSV local.
- **Critère d'acceptation** :
  - `controle.py` passe avec `réel / attendu` dans $[0{,}97 ; 1{,}03]$ par ligue et C1/UEL ;
  - Baisse de l'erreur sur les matchs à enjeux (`C1` / `CM` / `SE`) sans dégradation de la régularité pairs/impairs.

### [ ] AG-2 : Contributions non offensives des joueurs de champ (en unités de buts)
- **Modifications prévues** (`calcul/saison.py`, `calcul/actions.py`, `calcul/niveau.py`, `tests/simulations_juge.py`) :
  1. **Prévention directe M2** : `penaltyConceded`, `ownGoals`, `errorLeadToGoal`, `errorLeadToShot`, `clearanceOffLine`, `sixYardBlock`, `lastManTackle`, `blockedScoringAtt` calibrés sur `2013/14–2021/22` face à l'attendu de `(sp_m, lam_adv, minutes)` + `sans_biais`.
  2. **Contrôle, Progression & Récupération** : `buildup_xg = max(0, chain_xg - npxg - xa)`, `xpass_overperformance`, VAEP centré par état ($\Delta V - \mathbb{E}[\Delta V \mid s_{t-1}, \text{type}]$), et `containment_woe` / `tackle_poss_woe` / `aerial_poss_woe` / `possWonAtt3rd` ajustés à la part de possession adverse $2\,p_{\text{adv},m}$.
  3. **M1 xRAPM élargi** : inclure `UEL`, `UECL`, coupes nationales et sélections ayant 22 titulaires + remplacements ; régularisation séparée $(\lambda_{\text{att}}, \lambda_{\text{def}})$ et export séparé `M1_attaque` / `M1_defense`.
  4. **Juge Terrain Cross-Fitting ($B = 50$ partitions 50/50)** + 1 000 simulations nulles Séries A et B.
- **Critère d'acceptation** :
  - Effet positif net $> 2\sigma_{\text{sim}}$ au juge Cross-Fitting sur `2013/14–2021/22` et réduction de l'erreur $\Delta\text{xG}$ sur `2022/23–2023/24` ET `2024/25–2025/26` ;
  - Régularité pairs/impairs par poste détaillée $\ge$ V3.4-O ;
  - Si validé, intégration dans `niveau.py` (qui redevient « Niveau »).

### [ ] AG-3 : Évaluation complète des Gardiens de but (`M2-GK`, `Postes`, `Niveau`, `M3`)
- **Modifications prévues** (`calcul/saison.py`, `calcul/postes.py`, `calcul/analyse.py`, `calcul/votants.py`) :
  - Implémenter `M2-GK` en buts évités/ajoutés : $\Delta\text{Arrêts}$ (`gsaa` / `xgot_faced - buts_hors_pen_csc`), $\Delta\text{Penaltys}$ ($c_{\text{pen}}(\bar{p}_{\text{pen}}\text{penaltyFaced} - \text{penGoalsConceded})$), $\Delta\text{Surface}$ (`goodHighClaim`, `accurateKeeperSweeper`, `gkSmother` vs `crossNotClaimed`, `errorLeadToGoal/Shot`, `penaltyConceded`) et $\Delta\text{Relance}$ (`xpass_overperformance` + `chain_xg`).
  - Fallback automatique sur `saves` / `savedIbox` / `savedObox` pour les anciens matchs sans `xGOT`.
  - Ajouter le **10e onglet `Gardien`** dans `postes.py`, `reperes["Gardien"]` dans `analyse.py`, et l'indicatrice `est_gardien` dans `votants.py`.
- **Critère d'acceptation** :
  - Élimination des 15 gardiens manquants dans les nommés au Ballon d'Or ;
  - Corrélation pairs/impairs de `M2-GK` positive et cohérence d'échelle avec les joueurs de champ (meilleurs gardiens saisonniers entre $+12$ et $+22$ buts équivalents).

### [ ] AG-4 : Correction `postes.py` (VORP + possession) & Séparation Enjeu Titre / Top 4
- **Modifications prévues** (`calcul/postes.py`, `calcul/saison.py`) :
  - Remplacer `(Q @ w) * minutes / 3000` par `np.maximum(0, Q @ w - z0) * minutes / 3000` ($z_0 = -1{,}5$).
  - Ajuster `recuperation` par la part de passes adverses et corriger `difficulte()` pour séparer le Titre et le Top 4 C1 (fin de l'écrasement en Ligue 1).
- **Critère d'acceptation** :
  - Monotonie stricte par rapport aux minutes pour un profil constant à $Q \cdot w > z_0$ ;
  - Enjeu moyen d'un choc Top 4 en Ligue 1 comparable à celui de Bundesliga/Serie A à écart de points égal.

### [ ] AG-5 : Pack Ballon d'Or Multi-Ligues & Réentraînement natif Opta
- **Modifications prévues** (`calcul/saison.py`, `calcul/votants.py`, `modeles/`) :
  - Intégrer `MLS`, `Saudi_League`, `Brazilian_Serie_A`, `Argentine_Liga_Profesional` + `CONMEBOL_Libertadores`, `AFC_Champions_League_Elite`.
  - Calibrer automatiquement `OFF` (depuis `league_strength.parquet` + confrontations inter-ligues) et `FACTEUR` par régression Ridge des transferts ($L_1 \to L_2$).
  - Réentraîner `m2_*.txt` nativement sur Opta (`2013/14–2021/22`) et tester l'alignement année civile pour M3 $\le 2021$.
- **Critère d'acceptation** :
  - 100 % des nommés Ballon d'Or de champ + gardiens évalués sur `2012–2026` ;
  - Entropie croisée M3 améliorée ou maintenue sur `2012–2026` malgré l'élargissement du pool de candidats.

### [ ] AG-6 : Extension Historique `2008/09 – 2010/11` & Suite `pytest`
- **Modifications prévues** (`calcul/historique_2008.py`, `donnees/`, `tests/`) :
  - Collecteur hybride `pannadata` (`Euro 2008`, `Mondial 2010`, `Copa 2011`, `Eredivisie/UCL/UEL 2010/11`) + `WhoScored` F24 (`2009/10–2010/11`) + `ESPN API` & `European Soccer DB` (`2006/07–2008/09`) + votes RSSSF `2008–2011`.
  - Suite `tests/test_invariants.py` exécutée systématiquement avant tout calcul long.
