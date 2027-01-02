"""Tests rapides des invariants mathématiques et structurels de `the_best`."""
import json
import sys
from pathlib import Path
import numpy as np
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "calcul"))

import empreinte
import saison


def test_empreinte_et_manifeste_coherents():
    """Toutes les saisons publiées sont homogènes entre elles et alignées sur manifeste.json."""
    modele_actuel = empreinte.modele()
    assert len(modele_actuel) == 12 and int(modele_actuel, 16) >= 0
    publiees = empreinte.publiees()
    assert len(publiees) >= 16
    assert len(set(publiees.values())) == 1

    manifeste = json.loads((RACINE / "application" / "web" / "donnees" / "manifeste.json").read_text(encoding="utf-8"))
    for s, m in publiees.items():
        assert s in manifeste["saisons"]
        assert manifeste["saisons"][s]["modele"] == m


def test_lam_monotonie_et_symetrie():
    """Plus l'écart Elo est grand et plus le match est à domicile, plus l'espérance de buts augmente."""
    lam_dom = saison.lam("club", 1800, 1600, 1.0)
    lam_neu = saison.lam("club", 1800, 1600, 0.0)
    lam_ext = saison.lam("club", 1800, 1600, -1.0)
    lam_adv = saison.lam("club", 1600, 1800, -1.0)
    assert lam_dom > lam_neu > lam_ext > 0
    assert lam_dom > lam_adv


def test_issues_somme_un():
    """Les probabilités (victoire, nul) issues de Poisson somment dans ]0, 1[."""
    pv, pn = saison.issues(np.array([1.8, 0.9]), np.array([0.9, 1.8]))
    assert np.all((pv > 0) & (pn > 0) & (pv + pn < 1))
    assert pv[0] > pv[1]


def test_retrait_prior_ridge_exact():
    """Vérifie algébriquement la formule M1 : le retrait S[k, k]*lam*b0 annule l'influence du prior personnel."""
    rng = np.random.default_rng(42)
    n_obs, k = 40, 4
    X = rng.normal(size=(n_obs, k))
    y = X @ np.array([0.4, -0.2, 0.1, 0.0]) + rng.normal(scale=0.1, size=n_obs)
    lam = 50.0
    A = X.T @ X + lam * np.eye(k)
    S = np.linalg.inv(A)

    b0_nul = np.zeros(k)
    b0_fort = np.array([5.0, 0.0, 0.0, 0.0])

    b_nul = np.linalg.solve(A, X.T @ y + lam * b0_nul)
    b_fort = np.linalg.solve(A, X.T @ y + lam * b0_fort)

    net_nul = b_nul[0] - lam * S[0, 0] * b0_nul[0]
    net_fort = b_fort[0] - lam * S[0, 0] * b0_fort[0]
    assert np.isclose(net_nul, net_fort, atol=1e-10)


def test_vorp_monotone_sur_minutes():
    """Un décalage VORP max(0, q - z0) * min/3000 évite la pénalisation des joueurs à z < 0 qui jouent plus."""
    z0 = -1.5
    q = -0.4
    score_1800 = max(0.0, q - z0) * (1800 / 3000)
    score_4500 = max(0.0, q - z0) * (4500 / 3000)
    assert score_4500 > score_1800 > 0


def test_conservation_gsaa_centre():
    """La somme des (xGOT - buts) moins la correction de moyenne est exactement nulle."""
    xgot = np.array([1.2, 0.4, 2.1, 0.8])
    buts = np.array([1.0, 1.0, 1.0, 1.0])
    gsaa_brut = xgot - buts
    gsaa_centre = gsaa_brut - gsaa_brut.mean()
    assert np.isclose(gsaa_centre.sum(), 0.0, atol=1e-12)


def test_ag1_genres_et_poids_tour():
    """Les nouvelles competitions AG-1 ont toutes un genre et des poids de tour valides."""
    for comp in ("UEFA Nations League", "Coupe du monde des clubs", "Coupe du Portugal", "Coupe de la Ligue portugaise", "Éliminatoires Euro"):
        g = saison.genre(comp)
        assert g in saison.POIDS_TOUR
        assert len(saison.POIDS_TOUR[g]) == 6


def test_ag1_tours_europe_phase_ligue():
    """Les equipes avec >3 adversaires en phase de ligue ne sont pas classees en phase finale par erreur."""
    import pandas as pd
    rows = []
    teams = ["T1", "T2", "T3", "T4", "T5"]
    for i, a in enumerate(teams):
        for b in teams[i + 1:]:
            rows.append({"home_team_id": a, "away_team_id": b, "date": pd.Timestamp("2025-01-22")})
    df = pd.DataFrame(rows)
    tours = saison.tours_europe(df, 2024, "UCL")
    assert (tours == 0).all()


def test_ag2_ridge_asymetrique_retrait_prior():
    """Le retrait analytique du prior personnel reste exact avec REG_ATT != REG_DEF."""
    rng = np.random.default_rng(7)
    n_obs, k = 30, 3
    X_att = rng.normal(size=(n_obs, k))
    X_def = -rng.normal(size=(n_obs, k))
    X = np.hstack([X_att, X_def])
    y = X @ np.array([0.3, -0.1, 0.2, -0.2, 0.1, 0.0]) + rng.normal(scale=0.05, size=n_obs)
    reg_att, reg_def = 120.0, 180.0
    A = X.T @ X + np.diag([reg_att] * k + [reg_def] * k)
    S = np.linalg.inv(A)

    b0_nul = np.zeros(2 * k)
    b0_fort = np.array([2.0, 0.0, 0.0, -3.0, 0.0, 0.0])
    b_nul = np.linalg.solve(A, X.T @ y + np.r_[reg_att * b0_nul[:k], reg_def * b0_nul[k:]])
    b_fort = np.linalg.solve(A, X.T @ y + np.r_[reg_att * b0_fort[:k], reg_def * b0_fort[k:]])

    net_att_nul = b_nul[0] - (S[0, 0] * reg_att * b0_nul[0] + S[0, k] * reg_def * b0_nul[k])
    net_att_fort = b_fort[0] - (S[0, 0] * reg_att * b0_fort[0] + S[0, k] * reg_def * b0_fort[k])
    net_def_nul = b_nul[k] - (S[k, 0] * reg_att * b0_nul[0] + S[k, k] * reg_def * b0_nul[k])
    net_def_fort = b_fort[k] - (S[k, 0] * reg_att * b0_fort[0] + S[k, k] * reg_def * b0_fort[k])
    assert np.isclose(net_att_nul, net_att_fort, atol=1e-10)
    assert np.isclose(net_def_nul, net_def_fort, atol=1e-10)


def test_ag3_gardiens_merite_unifie():
    """Le module gardiens produit un classement coherent en unites de buts avec incertitude."""
    import pandas as pd
    import gardiens
    jm = pd.DataFrame([
        {"match_id": "m1", "player_id": "gk1", "team_id": "t1", "team_name": "C1", "date": pd.Timestamp("2025-02-01"),
         "competition": "Premier League", "type": "club", "tour": 0, "poste": "Goalkeeper", "minutes": 90.0,
         "tirs_xg": True, "gsaa": 1.8, "gsaa_minutes": 90.0, "saves": 5.0, "goalsConceded": 0.0, "penGoalsConceded": 0.0,
         "ownGoalsConceded": 0.0, "penaltyFaced": 1.0, "goodHighClaim": 2.0, "crossNotClaimed": 0.0,
         "accurateKeeperSweeper": 1.0, "gkSmother": 0.0, "errorLeadToGoal": 0.0, "errorLeadToShot": 0.0,
         "penaltyConceded": 0.0, "xpass_overperformance": 1.2, "chain_xg": 0.3},
        {"match_id": "m1", "player_id": "gk2", "team_id": "t2", "team_name": "C2", "date": pd.Timestamp("2025-02-01"),
         "competition": "Premier League", "type": "club", "tour": 0, "poste": "Goalkeeper", "minutes": 90.0,
         "tirs_xg": True, "gsaa": -1.2, "gsaa_minutes": 90.0, "saves": 1.0, "goalsConceded": 2.0, "penGoalsConceded": 0.0,
         "ownGoalsConceded": 0.0, "penaltyFaced": 0.0, "goodHighClaim": 0.0, "crossNotClaimed": 1.0,
         "accurateKeeperSweeper": 0.0, "gkSmother": 0.0, "errorLeadToGoal": 1.0, "errorLeadToShot": 0.0,
         "penaltyConceded": 0.0, "xpass_overperformance": -0.5, "chain_xg": 0.0},
    ])
    ctx = pd.DataFrame({"enjeu": [0.1, 0.1], "lam_adv": [1.3, 1.3]}, index=jm.index)
    tirs = pd.DataFrame([
        {"match_id": "m1", "team_id": "t2", "xgot": 1.8, "is_goal": False, "csc": False, "pen": False},
        {"match_id": "m1", "team_id": "t1", "xgot": 0.8, "is_goal": True, "csc": False, "pen": False},
        {"match_id": "m1", "team_id": "t1", "xgot": 0.3, "is_goal": True, "csc": False, "pen": False},
    ])
    gk_raw = gardiens.prepare_gardiens(jm, ctx, tirs, 2024, saison.FACTEUR, lambda c, t: 1.0, set(), saison.LIGUES)
    t_gk, _, _ = gardiens.score_gardiens(gk_raw, 90.0, 200, np.random.default_rng(42), saison.INTERVALLES, saison.CENTRE)
    assert list(t_gk.index) == ["gk1", "gk2"]
    assert t_gk.loc["gk1", "score"] > 0 > t_gk.loc["gk2", "score"]
    assert np.isclose(t_gk["score"].sum(), 0.0, atol=1e-9)
    assert np.isclose(t_gk["p1_poste"].sum(), 1.0, atol=1e-9)
    assert {"arrets", "penaltys_gk", "surface", "relance", "p1_poste"}.issubset(t_gk.columns)

    # Index non continu (comme dans les vraies donnees) + deux gardiens sur un meme match
    jm_non_cont = pd.DataFrame([
        {"match_id": "m10", "player_id": "gk_a", "team_id": "t1", "minutes": 60.0},
        {"match_id": "m10", "player_id": "gk_b", "team_id": "t1", "minutes": 30.0},
    ], index=[105, 412])
    tirs_nc = pd.DataFrame([
        {"match_id": "m10", "team_id": "t2", "player_id": "att1", "csc": False, "pen": False, "xgot": 1.2, "is_goal": True},
        {"match_id": "m10", "team_id": "t2", "player_id": "att1", "csc": False, "pen": True, "xgot": 0.8, "is_goal": False},
    ], index=[77, 88])
    tg_nc = gardiens._tirs_gardien(tirs_nc, jm_non_cont).set_index("player_id")
    assert np.isclose(tg_nc.loc["gk_a", "xgot_hors_pen"], 0.8, atol=1e-6)
    assert np.isclose(tg_nc.loc["gk_b", "xgot_hors_pen"], 0.4, atol=1e-6)
    assert np.isclose(tg_nc["buts_hors_pen"].sum(), 1.0, atol=1e-6)
    pg_nc = gardiens._penaltys_gardien(tirs_nc, jm_non_cont).set_index("player_id")
    assert np.isclose(pg_nc.loc["gk_a", "gk_pen_tirs"] + pg_nc.loc["gk_b", "gk_pen_tirs"], gardiens.P_PENALTY, atol=1e-6)


def test_ag3_penalty_ajuste_tireur():
    """Arreter un penalty contre un excellent tireur historique rapporte plus que contre un tireur moyen."""
    import pandas as pd
    import gardiens
    jm_gk = pd.DataFrame([
        {"match_id": "m1", "player_id": "gk1", "team_id": "t1", "minutes": 90.0},
        {"match_id": "m2", "player_id": "gk2", "team_id": "t2", "minutes": 90.0},
    ])
    # tireur_fort a 10/10 sur d'autres matchs ; tireur_moyen a 0/0 sur d'autres matchs
    tirs = pd.DataFrame([
        *[dict(match_id=f"other_{i}", player_id="tireur_fort", team_id="tx", pen=True, is_goal=True) for i in range(10)],
        dict(match_id="m1", player_id="tireur_fort", team_id="t_opp1", pen=True, is_goal=False),
        dict(match_id="m2", player_id="tireur_moyen", team_id="t_opp2", pen=True, is_goal=False),
    ])
    res = gardiens._penaltys_gardien(tirs, jm_gk).set_index("player_id").gk_pen_tirs
    assert res["gk1"] > res["gk2"] > 0.75


def test_modeles_lightgbm_chargent():
    """Tous les modeles LightGBM m2_*.txt et actions_*.txt se chargent sans erreur meme sous Windows CRLF."""
    import lightgbm as lgb
    for f in (*[saison.MODELES / f"m2_{k}.txt" for k in ("buts", "xg", "passes", "xa", "constr")],
              saison.MODELES / "actions_marquer.txt", saison.MODELES / "actions_encaisser.txt"):
        m = lgb.Booster(model_str=f.read_text(encoding="utf-8").replace("\r\n", "\n"))
        assert m.num_trees() > 50


def test_ag5_pack_ballon_dor_et_calibrage():
    """Le Pack Ballon d'Or est configure et calibrage.py estime correctement un ecart de ligue."""
    import pandas as pd
    import calibrage
    for comp in ("MLS", "Saudi Pro League", "Serie A Brésil", "Liga Profesional Argentina", "Copa Libertadores", "AFC Champions League"):
        assert comp in saison.FACTEUR
        assert saison.genre(comp) in saison.POIDS_TOUR
    df = pd.DataFrame([
        {"player_id": "p1", "saison": 2022, "competition": "Premier League", "minutes": 2500, "apport": 5.0},
        {"player_id": "p1", "saison": 2023, "competition": "MLS", "minutes": 2500, "apport": 12.0},
        {"player_id": "p2", "saison": 2022, "competition": "La Liga", "minutes": 2000, "apport": 4.0},
        {"player_id": "p2", "saison": 2023, "competition": "Premier League", "minutes": 2000, "apport": 3.8},
    ])
    res = calibrage.calibre_facteurs_transferts(df, saison.CINQ)
    assert res["MLS"]["delta_10m"] > 0.5
    assert 0.35 <= res["MLS"]["facteur"] < 1.0


def test_ag6_historique_2008():
    """Le parseur ESPN 2007/08 reconstruit postes, minutes, remplacements, buts et penaltys."""
    import historique_2008
    assert historique_2008.map_position("Left Winger", "LW", True) == ("Striker", "Left")
    assert historique_2008.map_position("Goalkeeper", "G", True) == ("Goalkeeper", "Centre")
    assert historique_2008.map_position("Forward", "F", False) == ("Substitute", "")
    assert historique_2008.parse_minute("45'+2'") == 45
    assert historique_2008.parse_minute("118'") == 118

    sample = {
        "rosters": [
            {"team": {"id": "360", "displayName": "Manchester United"}, "formation": "4-4-2", "roster": [
                {"athlete": {"id": "1", "displayName": "Edwin van der Sar"}, "starter": True, "position": {"displayName": "Goalkeeper"},
                 "stats": [{"name": "saves", "value": 4}, {"name": "goalsConceded", "value": 1}]},
                {"athlete": {"id": "2", "displayName": "Cristiano Ronaldo"}, "starter": True, "subbedOut": True, "position": {"displayName": "Right Winger"},
                 "stats": [{"name": "totalGoals", "value": 1}, {"name": "goalAssists", "value": 0}]},
                {"athlete": {"id": "3", "displayName": "Nani"}, "starter": False, "subbedIn": True, "position": {"displayName": "Midfielder"},
                 "stats": [{"name": "totalGoals", "value": 0}]},
            ]},
        ],
        "keyEvents": [
            {"type": {"text": "Goal"}, "clock": {"displayValue": "26'"}, "team": {"id": "360"}, "participants": [{"athlete": {"id": "2"}}]},
            {"type": {"text": "Penalty - Scored"}, "clock": {"displayValue": "70'"}, "team": {"id": "360"}, "participants": [{"athlete": {"id": "2"}}]},
            {"type": {"text": "Substitution"}, "clock": {"displayValue": "75'"}, "team": {"id": "360"}, "participants": [{"athlete": {"id": "3"}}, {"athlete": {"id": "2"}}]},
            {"type": {"text": "Goal - Shootout"}, "clock": {"displayValue": "120'"}, "team": {"id": "360"}, "participants": [{"athlete": {"id": "3"}}]},
        ],
    }
    jm, ev, tirs = historique_2008._parse_summary(sample, "espn_240721", "UCL", "2007-2008", "espn_t_360", "espn_t_363")
    by_id = {r["player_id"]: r for r in jm}
    assert by_id["espn_p_1"]["minsPlayed"] == 90.0
    assert by_id["espn_p_1"]["saves"] == 4.0
    assert by_id["espn_p_2"]["minsPlayed"] == 75.0
    assert by_id["espn_p_3"]["minsPlayed"] == 15.0
    assert by_id["espn_p_3"]["position"] == "Substitute"
    assert len(ev) == 1 and ev[0]["player_on_id"] == "espn_p_3" and ev[0]["player_off_id"] == "espn_p_2"
    assert len(tirs) == 2 and any(t["situation"] == "Penalty" and t["is_goal"] for t in tirs)

    # Cas stats=[] (ex. Liverpool 2007/08) : les buts sont reconstruits depuis keyEvents
    sample_empty_stats = {
        "rosters": [{"team": {"id": "364", "displayName": "Liverpool"}, "formation": "4-2-3-1", "roster": [
            {"athlete": {"id": "24257", "displayName": "Fernando Torres"}, "starter": True, "position": {"displayName": "Forward"}, "stats": []},
        ]}],
        "keyEvents": [
            {"type": {"text": "Goal"}, "clock": {"displayValue": "28'"}, "team": {"id": "364"}, "participants": [{"athlete": {"id": "24257"}}]},
            {"type": {"text": "Goal"}, "clock": {"displayValue": "29'"}, "team": {"id": "364"}, "participants": [{"athlete": {"id": "24257"}}]},
            {"type": {"text": "Goal"}, "clock": {"displayValue": "61'"}, "team": {"id": "364"}, "participants": [{"athlete": {"id": "24257"}}]},
        ],
    }
    jm2, _, _ = historique_2008._parse_summary(sample_empty_stats, "espn_220469", "EPL", "2007-2008", "espn_t_364", "espn_t_369")
    assert jm2[0]["goals"] == 3.0
    assert historique_2008.LIGUES_ESPN["bra.1"] == "Brazilian_Serie_A"
    assert historique_2008.LIGUES_ESPN["conmebol.libertadores"] == "CONMEBOL_Libertadores"

    # 2.4 : Casillas reuni avec ses 7 matchs de Coupe du monde 2010, Bruno separe, 0 collision de date
    brut = saison.RACINE / "brut"
    if (brut / "opta_player_stats.parquet").exists():
        import pandas as pd, pyarrow.parquet as pq, tempfile
        from pathlib import Path
        historique_2008._A_VERIFIER.clear()
        carte = historique_2008._carte_opta(brut)
        cas_cands = carte["par_nom"].get("iker casillas", set())
        assert "76ovpt7s5hxxvjswosxlg628l" in cas_cands
        wc10_cas = pq.read_table(brut / "opta_player_stats.parquet", columns=["match_id"],
                                 filters=[("player_id", "==", "76ovpt7s5hxxvjswosxlg628l"), ("competition", "==", "World_Cup"), ("season", "==", "2010 South Africa")]).to_pandas()
        assert len(wc10_cas.match_id.unique()) == 7

        # Test _unifie_ids sur cache synthetique + vrai _carte_opta : Casillas unifie, 2 Bruno separes
        with tempfile.TemporaryDirectory() as td:
            tb = Path(td)
            cache_pkl = {
                "fx": pd.DataFrame([
                    {"match_id": "espn_m1", "match_date": "2008-03-01"},
                    {"match_id": "espn_m2", "match_date": "2008-03-01"},
                ]),
                "jm": pd.DataFrame([
                    {"match_id": "espn_m1", "player_id": "espn_p_11811", "player_name": "Iker Casillas", "first_name": "Iker", "team_name": "Real Madrid"},
                    {"match_id": "espn_m1", "player_id": "espn_p_b1", "player_name": "Bruno", "first_name": "Bruno", "team_name": "Villarreal"},
                    {"match_id": "espn_m2", "player_id": "espn_p_b2", "player_name": "Bruno", "first_name": "Bruno", "team_name": "Flamengo"},
                ]),
                "ev": pd.DataFrame(),
                "pen": pd.DataFrame(),
            }
            chemins = historique_2008._chemins(tb, 2007)
            for k, df_k in cache_pkl.items():
                df_k.to_parquet(chemins[k], index=False)
            assert historique_2008.empreinte_cache(tb)
            historique_2008._A_VERIFIER.clear()
            historique_2008._TABLE_OPTA.clear()
            historique_2008._CARTE_OPTA[str(tb)] = carte
            res = historique_2008._unifie_ids(tb, cache_pkl["jm"])
            ids_res = dict(zip(cache_pkl["jm"]["player_id"], res["player_id"]))
            assert ids_res["espn_p_11811"] == "76ovpt7s5hxxvjswosxlg628l"
            assert ids_res["espn_p_b1"] != ids_res["espn_p_b2"]
            # Stabilite sur sous-ensemble et a_verifier() sans doublons
            res_sub = historique_2008._unifie_ids(tb, cache_pkl["jm"].iloc[:1])
            assert res_sub["player_id"].iloc[0] == ids_res["espn_p_11811"]
            n_av = len(historique_2008.a_verifier(tb))
            historique_2008._unifie_ids(tb, cache_pkl["jm"])
            assert len(historique_2008.a_verifier(tb)) == n_av and any(x["nom"] == "Bruno" for x in historique_2008.a_verifier(tb))
            # Point C : liens manuels versionnes (Kaka, Diego, Julio Cesar, Maicon, Nani)
            liens_m, _ = historique_2008._liens_manuels()
            for eid, oid in (("espn_p_21364", "3fstnxl4kin23gnhpykbap0id"), ("espn_p_56727", "3og100sj1tjv418105hs50p91"), ("espn_p_39748_espn_t_110", "caf9jfabnsw7e7pi6qv6qblqt"), ("espn_p_38650", "3niaeqwipxk1pbrex0p26tvx1"), ("espn_p_67716", "nf5y7om644176c52n91ptsyd")):
                assert liens_m[eid]["opta_id"] == oid and liens_m[eid].get("preuve")

    # Cas tirs sans xGOT (ex. 2008/09 sans xGOT) : _tirs_gardien doit retourner player_id
    import numpy as np, pandas as pd, gardiens
    t_no_xgot = pd.DataFrame([{"match_id": "m1", "team_id": "t2", "csc": False, "pen": False, "xgot": np.nan, "is_goal": True}])
    jm_gk = pd.DataFrame([{"match_id": "m1", "team_id": "t1", "player_id": "gk1", "minutes": 90.0}])
    tg = gardiens._tirs_gardien(t_no_xgot, jm_gk)
    assert "player_id" in tg.columns and tg.empty


def test_votants_et_analyse_couverture_competitions():
    """votants.tableau supporte l'absence des ligues hors Top 5 et analyse.COMPETITIONS couvre toutes les competitions."""
    import pandas as pd
    import analyse, votants
    for c in (*saison.LIGUES, *saison.EUROPE.values(), *saison.COUPES.values(), *saison.SUPERCOUPES.values(), *saison.TOURNOIS.values(), *saison.SELECTIONS_SUPP.values()):
        assert c in analyse.COMPETITIONS
    t = pd.DataFrame([
        {"poste": "Attack", "score": 20.0, "buts": 25.0, "passes": 5.0},
        {"poste": "Midfield", "score": 15.0, "buts": 10.0, "passes": 12.0},
    ], index=["p1", "p2"])
    d = pd.DataFrame([
        {"match_id": "m1", "player_id": "p1", "team_id": "t1", "team_name": "Manchester United", "competition": "Premier League", "type": "club", "minutes": 900.0, "buts": 10.0, "passes_d": 2.0, "tour": 0, "domicile": True},
        {"match_id": "m1", "player_id": "p2", "team_id": "t2", "team_name": "Chelsea", "competition": "Premier League", "type": "club", "minutes": 900.0, "buts": 2.0, "passes_d": 5.0, "tour": 0, "domicile": False},
    ])
    jm = pd.DataFrame([
        {"player_id": "p1", "player_name": "Cristiano Ronaldo", "first_name": "Cristiano", "last_name": "Ronaldo"},
        {"player_id": "p2", "player_name": "Frank Lampard", "first_name": "Frank", "last_name": "Lampard"},
    ])
    M = pd.DataFrame([
        {"match_id": "m1", "competition": "Premier League", "home_team_id": "t1", "away_team_id": "t2", "home_team": "Manchester United", "away_team": "Chelsea", "home_score": 2.0, "away_score": 1.0, "Eh_c": 1900.0, "Ea_c": 1850.0},
    ])
    X, _, _, info = votants.tableau({"t": t, "d": d, "jm": jm, "matchs": M}, 2007, {"Cristiano Ronaldo": 277})
    assert len(X) == 2 and "Premier League" in info["champions"]

    # Point A : hors score (ex. Asian_Cup_Qualifiers) ne telecharge/lit aucun events_*.parquet
    import complements
    jm_hs = pd.DataFrame([{
        "match_id": "m_acq", "player_id": "p1", "team_id": "t1", "code": "Asian_Cup_Qualifiers",
        "season": "2015-2016", "saison": 2015, "totalPass": 0.0, "position": "Attacking Midfielder",
        "position_side": "Left", "gameStarted": 1.0, "shirt_number": 10.0,
    }])
    jm_out, xa_out, connu_out = complements.totaux(saison.RACINE / "brut", jm_hs.copy(), {("Asian_Cup_Qualifiers", "2015-2016")})
    assert len(jm_out) == 1 and xa_out.isna().all() and not bool(connu_out.iloc[0])
    jm_p = complements.postes(saison.RACINE / "brut", jm_hs.copy())
    assert len(jm_p) == 1

    # 2.2 : SELECTIONS_SUPP survivent a forces() (avec donnees reelles si opta_fixtures present)
    brut = saison.RACINE / "brut"
    if (brut / "opta_fixtures.parquet").exists() and (brut / "EloRatings.csv").exists():
        fx_24, mt_cal = saison.calendrier(brut, 2024, pd.Timestamp("2025-07-31"), options=saison.OPTIONS)
        mt_frc, _ = saison.forces(brut, fx_24, mt_cal)
        uefa_conmebol = {"UEFA Nations League", "Éliminatoires Mondial (UEFA)", "Éliminatoires Mondial (CONMEBOL)"}
        sel_frc = mt_frc[(mt_frc.saison == 2024) & mt_frc.competition.isin(uefa_conmebol)]
        assert len(sel_frc) == 282

        # 2.3 : UCL/UEL 2010/11 sur la sortie de complements.feuilles() (159 UCL, 257 UEL, 0 but perdu, 2 matchs a 21 titulaires)
        # Note : Messi a 12 matchs dans complements.feuilles() en UCL 2010/11 car son entree a la 61e contre Rubin Kazan
        # (3m5vfkild22jr7ipsjcqqr8b9, 0 but) est absente d'opta_events.parquet ; ses 12 buts sont tous conserves.
        import complements
        fx_rec = complements.calendrier(brut, fx_24.drop(columns=["date"]))
        ucl_10 = fx_rec[(fx_rec.competition == "UCL") & (fx_rec.season == "2010-2011")]
        uel_10 = fx_rec[(fx_rec.competition == "UEL") & (fx_rec.season == "2010-2011")]
        assert len(ucl_10) == 159 and len(uel_10) == 257
        st_ucl = complements.feuilles(brut, list(ucl_10.match_id), ["goals", "goalAssist", "player_name"])
        messi_ucl = st_ucl[st_ucl.player_id == "c5ryhn04g9goikd0blmh83aol"]
        assert len(messi_ucl) == 12 and int(messi_ucl.goals.sum()) == 12
        # Remplacants buteurs sans entree connue : minutes estimees et 0 but perdu
        for nom, buts_attendus in (("Borriello", 4), ("Vela", 2), ("Eduardo da Silva", 4), ("Pizarro", 3)):
            sub = st_ucl[st_ucl.player_name.str.contains(nom, na=False)]
            assert int(sub.goals.sum()) == buts_attendus and sub.minutes_estimees.any()
        assert len(st_ucl[st_ucl.match_id == "a225z9bqm12801wgpc4b4e5sl"]) > 20
        st_uel = complements.feuilles(brut, list(uel_10.match_id), ["goals", "player_name"])
        assert len(st_uel[st_uel.match_id == "8ov776jtvv78y085oygbjbsnp"]) > 20
        assert int(st_uel[st_uel.player_name.str.contains("Krasi", na=False)].goals.sum()) == 1


@pytest.mark.lent
def test_hors_score_saison_2024_complete():
    """Suite complete (lente) : depuis calendrier() et joueurs(), avec et sans hors score sur tout 2024/25 -> ecart <= 0.001."""
    import pandas as pd
    brut = saison.RACINE / "brut"
    if (brut / "opta_fixtures.parquet").exists() and (brut / "EloRatings.csv").exists():
        fx_24, mt_24 = saison.calendrier(brut, 2024, pd.Timestamp("2025-07-31"), options=saison.OPTIONS)
        mt_24, _ = saison.forces(brut, fx_24, mt_24)
        mt_24["Eh_brut"], mt_24["Ea_brut"] = mt_24.Eh, mt_24.Ea
        mt_avec = mt_24[mt_24.saison == 2024].copy()
        mt_sans = mt_avec[~mt_avec.competition.isin(saison.SELECTIONS_SUPP.values())].copy()
        jm_avec = saison.joueurs(brut, mt_avec, 2024)
        jm_sans = saison.joueurs(brut, mt_sans, 2024)
        sp_avec = jm_avec[~jm_avec.competition.isin(saison.SELECTIONS_SUPP.values())].set_index(["match_id", "player_id"]).sp
        sp_sans = jm_sans.set_index(["match_id", "player_id"]).sp
        assert (sp_avec == sp_sans).all()
        ids = list(mt_avec.match_id)
        tirs_24 = saison.tirs(brut, ids)
        seg_24 = saison.segments(brut, mt_avec, 2024, saison.OPTIONS["xg_partout"])
        ctx_avec = saison.contexte(mt_24, jm_avec, 2024, np.random.default_rng(42))
        ctx_sans = saison.contexte(mt_24[~mt_24.competition.isin(saison.SELECTIONS_SUPP.values())], jm_sans, 2024, np.random.default_rng(42))
        t_avec, _, _, _, gk_avec = saison.merite(jm_avec, ctx_avec, seg_24, 2024, 1.0, 50, np.random.default_rng(42), options=saison.OPTIONS, tirs_df=tirs_24)
        t_sans, _, _, _, gk_sans = saison.merite(jm_sans, ctx_sans, seg_24, 2024, 1.0, 50, np.random.default_rng(42), options=saison.OPTIONS, tirs_df=tirs_24)
        assert float((t_avec["score"] - t_sans["score"]).abs().max()) <= 0.001
        assert float((gk_avec["score"] - gk_sans["score"]).abs().max()) <= 0.001


def test_table_espn_empreinte_et_conflit_manuel(tmp_path, monkeypatch):
    """L'empreinte de la table ESPN inclut code + Opta, et un lien manuel en conflit de date est rejete."""
    import pandas as pd
    import historique_2008 as h2008

    brut = tmp_path / "brut"
    brut.mkdir()
    pd.DataFrame([
        {"match_id": "espn_m_1", "competition": "EPL", "season": "2007-2008", "match_date": "2007-09-01", "home_team_id": "t1", "away_team_id": "t2"},
    ]).to_parquet(brut / "espn_fx_2007.parquet", index=False)
    pd.DataFrame([
        {"match_id": "espn_m_1", "player_id": "espn_p_999", "player_name": "Test Player", "first_name": "Test", "last_name": "Player", "team_id": "t1", "team_name": "Club A", "minutes": 90},
    ]).to_parquet(brut / "espn_jm_2007.parquet", index=False)
    pd.DataFrame([
        {"match_id": "opta_m_1", "player_id": "opta_1", "player_name": "Other", "first_name": "Other", "last_name": "Guy", "team_name": "Club B", "match_date": "2007-09-01", "competition": "UCL", "season": "2007-2008"},
    ]).to_parquet(brut / "opta_player_stats.parquet", index=False)

    monkeypatch.setattr(h2008, "_liens_manuels", lambda: ({"espn_p_999": {"opta_id": "opta_1"}}, "h_test"))
    h2008._CARTE_OPTA.clear()
    h2008._TABLE_OPTA.clear()
    tbl = h2008._table_globale(brut)
    emp = tbl["empreinte"]
    assert "code_h2008" in emp and "opta_joueurs" in emp and "opta_stats" in emp and emp["opta_stats"]["octets"] > 0
    assert "espn_p_999" not in tbl["table"]
    assert any(x["espn_id"] == "espn_p_999" and "conflit_date_lien_manuel" in x["raison"] for x in tbl["a_verifier"])
    h2008._CARTE_OPTA.clear()
    h2008._TABLE_OPTA.clear()


def test_prevention_et_controle_def_hors_score():
    """3.3 : prevention et controle_def exclus du score, des tirages, de l'apport et de Niveau ; NaN si absents."""
    import pandas as pd
    assert {"prevention", "controle_def"}.isdisjoint(set(saison.apport_match(pd.DataFrame([{
        "p_buts_eq": 0.0, "p_buts_ref": 0.0, "p_xg_eq": 0.0, "p_xg_ref": 0.0,
        "p_passes_eq": 0.0, "p_passes_ref": 0.0, "p_xa_eq": 0.0, "p_xa_ref": 0.0,
        "p_constr_eq": 0.0, "p_constr_ref": 0.0,
        "a_xg": True, "a_passes": True, "a_actions": True,
        "npg": 1.0, "npxg": 0.5, "passes_d": 0.0, "xa": 0.2, "constr": 0.1,
        "pen_net": 0.0, "prev_net": 5.0, "def_net": 5.0, "competition": "Premier League",
    }])).columns))

    brut = saison.RACINE / "brut"
    if (brut / "opta_fixtures.parquet").exists() and (brut / "EloRatings.csv").exists():
        fx, mt = saison.calendrier(brut, 2024, pd.Timestamp("2025-07-31"), options=saison.OPTIONS)
        mt, _ = saison.forces(brut, fx, mt)
        mt["Eh_brut"], mt["Ea_brut"] = mt.Eh, mt.Ea
        mt_24 = mt[mt.saison == 2024].copy()
        # Echantillon rapide sur Premier League pour verifier l'invariant exact de merite()
        mt_epl = mt_24[mt_24.competition == "Premier League"].head(40).copy()
        jm = saison.joueurs(brut, mt_epl, 2024)
        ctx = saison.contexte(mt_24, jm, 2024, np.random.default_rng(42))
        seg = saison.segments(brut, mt_epl, 2024, saison.OPTIONS["xg_partout"])
        tirs_df = saison.tirs(brut, list(mt_epl.match_id))
        t, d, moy_tot, tous, _ = saison.merite(jm, ctx, seg, 2024, 0.1, 20, np.random.default_rng(42), options=saison.OPTIONS, tirs_df=tirs_df)
        somme_volets = t["finition"] + t["creation"] + t["construction"] + t["penaltys_v"] + t["impact"]
        assert float((somme_volets - (t["score"] + moy_tot)).abs().max()) < 1e-6

        # Verifier l'absence de couverture -> NaN
        jm_sans_xm = jm.copy()
        jm_sans_xm["actions"] = False
        jm_sans_xm["chain_xg"] = np.nan
        t2, _, _, _, _ = saison.merite(jm_sans_xm, ctx, seg, 2024, 0.1, 20, np.random.default_rng(42), options=saison.OPTIONS, tirs_df=tirs_df)
        assert t2["prevention"].isna().all() and t2["controle_def"].isna().all()


def test_decalage_ligues_invariant():
    """3.1c : DECALAGE remis a 0 (echec consigne par biais d'age) et filtre IC95 de calibre_decalage."""
    import pandas as pd
    assert set(saison.AUTRES.values()).issubset(set(saison.DECALAGE.keys()))
    for lg in saison.AUTRES.values():
        assert saison.DECALAGE[lg] == 0.0
    assert saison.POIDS_TOUR["mondial_clubs"] == (1.25, 1.5, 1.75, 2.0, 2.5, 3.25)
    assert saison.POIDS_TOUR["libertadores"] == saison.POIDS_TOUR["europa"]
    assert saison.genre("African Cup of Nations") == "can" and saison.POIDS_TOUR["can"] == (1.3, 1.5, 1.75, 2.15, 2.6, 3.25)

    import calibre_decalage as cd
    rows_cd = []
    # 10 joueurs Brésil -> Top 5 (+0.04) et 10 Top 5 -> Brésil (-0.04) => IC95 exclut 0 dans les deux sens
    for k in range(10):
        rows_cd.append({"player_id": f"b_arr_{k}", "saison": 2018, "competition": "Serie A Brésil", "minutes": 1800, "apport": 0.0})
        rows_cd.append({"player_id": f"b_arr_{k}", "saison": 2019, "competition": "Premier League", "minutes": 1800, "apport": 0.8 + 0.02 * (k % 3)})
        rows_cd.append({"player_id": f"b_dep_{k}", "saison": 2018, "competition": "Premier League", "minutes": 1800, "apport": 0.8 + 0.02 * (k % 3)})
        rows_cd.append({"player_id": f"b_dep_{k}", "saison": 2019, "competition": "Serie A Brésil", "minutes": 1800, "apport": 0.0})
    res_cd = cd.calibre_decalages(pd.DataFrame(rows_cd))
    assert res_cd["decalages"]["Serie A Brésil"] > 0 and res_cd["decalages"]["MLS"] == 0.0


def test_xi_garde_fous_4_1():
    """4.1 : refuser un XI si un joueur n'a pas de note, si un total est vide ou s'il n'y a pas de gardien."""
    import pandas as pd
    import postes
    # Cas 1 : moins de 10 joueurs -> aucune formation valide
    val_court = pd.DataFrame(1.0, index=[f"p{i}" for i in range(9)], columns=[*postes.POIDS])
    assert postes.onze(val_court) == {}
    # Cas 2 : un poste requis n'a aucun joueur note (NaN partout pour Lateral droit) -> formation exclue
    val_nan = pd.DataFrame(1.0, index=[f"p{i}" for i in range(11)], columns=[*postes.POIDS])
    val_nan["Latéral droit"] = np.nan
    assert postes.onze(val_nan) == {}
    # Cas 3 : aucun gardien -> volet_application refuse le XI (onze=None)
    val_ok = pd.DataFrame(1.0, index=[f"p{i}" for i in range(11)], columns=[*postes.POIDS])
    xi_ok = postes.onze(val_ok)
    assert len(xi_ok) == len(postes.FORMATIONS)
    r_vide = pd.DataFrame({
        "club": ["C"] * 11, "groupe": ["Avant-centre"] * 11, "numero": [9] * 11,
        "minutes": [1800] * 11, "rang": list(range(1, 12)), "bas": [1] * 11, "haut": [2] * 11,
        "premier": [0.1] * 11, "effectif": [11] * 11,
        **{f"c_{k}": [50.0] * 11 for k in postes.QUALITES},
    }, index=val_ok.index)
    noms = {i: i for i in val_ok.index}
    ident = {i: i for i in val_ok.index}
    app = postes.volet_application(r_vide, xi_ok, pd.DataFrame(), noms, ident, 1.0)
    assert app["onze"] is None


@pytest.mark.lent
def test_xi_4_2_4_3_deux_saisons():
    """4.2 & 4.3 : appels reels sur 2015/16 et 2024/25 avec jp complet (comparaison XI main + repere poss=True)."""
    import pandas as pd
    import complements, postes
    assert postes.VORP_Z0 == 0.0
    brut = saison.RACINE / "brut"
    attendus_main = {
        2015: ("4-4-2", {"Filipe Luís", "M. Hummels", "Thiago Silva", "I. Abate", "Neymar", "I. Gueye", "T. Kroos", "L. Messi", "Z. Ibrahimović", "Cristiano Ronaldo"}),
        2024: ("4-2-3-1", {"M. Mittelstädt", "N. Schlotterbeck", "V. van Dijk", "F. Valverde", "J. Kimmich", "M. Locatelli", "Raphinha", "Bruno Fernandes", "O. Dembélé", "K. Mbappé"}),
    }
    if (brut / "opta_fixtures.parquet").exists() and (brut / "events_EPL.parquet").exists():
        for yr, (f_exp, noms_exp) in attendus_main.items():
            fx, mt = saison.calendrier(brut, yr, pd.Timestamp(f"{yr+1}-08-01"), options=saison.OPTIONS)
            jm = saison.joueurs(brut, mt, yr)
            jp = jm[~jm.competition.isin([*saison.AJOUTS.values(), *saison.AUTRES.values()])].reset_index(drop=True)
            jp["dribbles"], jp["dribbles_connus"] = complements.dribbles(brut, jp)
            _, xi_main = postes.classe(jp, saison.ACTIONS, saison.CINQ, saison.MINUTES_PLEINES, np.random.default_rng(42), possession=False, poste_minutes=False)
            f_main = max(xi_main, key=lambda f: xi_main[f]["total"])
            assert f_main == f_exp
            noms_main = {jp.loc[jp.player_id == i, "player_name"].iloc[0] for i, _, _ in xi_main[f_main]["joueurs"]}
            assert noms_main == noms_exp

            rp, xi = postes.classe(jp, saison.ACTIONS, saison.CINQ, saison.MINUTES_PLEINES, np.random.default_rng(42), possession=True, poste_minutes=True)
            assert len(xi) == len(postes.FORMATIONS)
            f_best = max(xi, key=lambda f: xi[f]["total"])
            js = xi[f_best]["joueurs"]
            assert len(js) == 10 and len({i for i, _, _ in js}) == 10
            cmins = [float(rp[(rp.groupe == gr) & rp.score.notna()].score.corr(rp[(rp.groupe == gr) & rp.score.notna()].minutes)) for gr in postes.POIDS]
            assert float(np.nanmean(cmins)) < 0.40


def test_xi_poste_choisi_4_4():
    """4.4 : la valeur d'un joueur au poste choisi depend de ses minutes a ce poste, pas de son total toutes positions."""
    import pandas as pd
    import postes
    rng = np.random.default_rng(7)
    rows = []
    # 1 joueur par slot de 4-3-3 (+1 par poste pour std > 0) + 1 polyvalent (630 min LD, 1800 min MC)
    profils = [
        ("lg1", "Defender", 3), ("lg2", "Defender", 3),
        ("dc1", "Defender", 5), ("dc2", "Defender", 6), ("dc3", "Defender", 5),
        ("ld1", "Defender", 2), ("ld2", "Defender", 2),
        ("md1", "Defensive Midfielder", 4), ("md2", "Defensive Midfielder", 4),
        ("mc1", "Midfielder", 8), ("mc2", "Midfielder", 7), ("mc3", "Midfielder", 8),
        ("ag1", "Striker", 11), ("ag2", "Striker", 11),
        ("ac1", "Striker", 9), ("ac2", "Striker", 9),
        ("ad1", "Striker", 7), ("ad2", "Striker", 7),
    ]
    for idx, (pid, pos, fp) in enumerate(profils):
        for m in range(25):
            bonus = 1 if idx % 2 == 0 else 0
            rows.append({"match_id": f"m{m}", "team_id": f"t{idx % 3}", "team_name": f"C{idx % 3}", "competition": "Premier League",
                         "player_id": pid, "player_name": pid, "position": pos, "position_side": "Left" if pid[:2] in ("lg", "ag") else ("Right" if pid[:2] in ("ld", "ad") else "Centre"), "formation_place": fp,
                         "minutes": 90, "shirt_number": fp, "buts": bonus, "penaltys": 0, "passes_d": 0, "xa": 0.1 + 0.05 * (idx % 2), "npxg": 0.05,
                         "tacles_tentes": 3 + bonus, "dribbles_subis": 1, "aeriens_gagnes": 2 + bonus, "aeriens_perdus": 1,
                         "tacles": 2 + bonus, "interceptions": 2 + bonus, "recuperations": 5 + bonus, "passes_avant": 10 + bonus,
                         "entrees_dernier_tiers": 3 + bonus, "relances_longues": 2 + bonus, "passes_cles": 1 + bonus, "entrees_surface": 1 + bonus,
                         "passes": 45, "passes_reussies": 38 + bonus, "controles_rates": 1, "ballons_perdus": 5, "touches": 60,
                         "dribbles": 1 + bonus, "dribbles_connus": True, "tirs_xg": True})
    for m in range(27):
        is_ld = m < 7
        rows.append({"match_id": f"m{m}", "team_id": "t0", "team_name": "C0", "competition": "Premier League",
                     "player_id": "poly", "player_name": "Polyvalent", "position": "Defender" if is_ld else "Midfielder", "position_side": "Right" if is_ld else "Centre",
                     "formation_place": 2 if is_ld else 8, "minutes": 90, "shirt_number": 6, "buts": 0, "penaltys": 0,
                     "passes_d": 0, "xa": 0.15, "npxg": 0.05, "tacles_tentes": 4, "dribbles_subis": 1,
                     "aeriens_gagnes": 3, "aeriens_perdus": 1, "tacles": 3, "interceptions": 3, "recuperations": 6,
                     "passes_avant": 12, "entrees_dernier_tiers": 4, "relances_longues": 3, "passes_cles": 2,
                     "entrees_surface": 2, "passes": 50, "passes_reussies": 44, "controles_rates": 1,
                     "ballons_perdus": 4, "touches": 65, "dribbles": 2, "dribbles_connus": True, "tirs_xg": True})
    jm_syn = pd.DataFrame(rows)
    actions_syn = {k: k for k in saison.ACTIONS}
    _, xi = postes.classe(jm_syn, actions_syn, ["Premier League"], 900, rng, possession=True)
    ld_ids = [pid for pid, pos, v in xi["4-3-3"]["joueurs"] if pos == "Latéral droit"]
    assert ld_ids != ["poly"]


def test_xi_formations_egalite_4_6():
    """4.6 : incertitude des formations par tirages de poids et drapeau egalite dans classe/volet_application."""
    import pandas as pd
    import postes
    rng = np.random.default_rng(12)
    rows = []
    profils = [
        ("lg1", "Defender", 3), ("lg2", "Defender", 3),
        ("dc1", "Defender", 5), ("dc2", "Defender", 6), ("dc3", "Defender", 5),
        ("ld1", "Defender", 2), ("ld2", "Defender", 2),
        ("md1", "Defensive Midfielder", 4), ("md2", "Defensive Midfielder", 4),
        ("mc1", "Midfielder", 8), ("mc2", "Midfielder", 7), ("mc3", "Midfielder", 8),
        ("mo1", "Attacking Midfielder", 10), ("mo2", "Attacking Midfielder", 10),
        ("ag1", "Striker", 11), ("ag2", "Striker", 11),
        ("ac1", "Striker", 9), ("ac2", "Striker", 9),
        ("ad1", "Striker", 7), ("ad2", "Striker", 7),
    ]
    for idx, (pid, pos, fp) in enumerate(profils):
        for m in range(25):
            bonus = 1 if idx % 2 == 0 else 0
            rows.append({"match_id": f"m{m}", "team_id": f"t{idx % 3}", "team_name": f"C{idx % 3}", "competition": "Premier League",
                         "player_id": pid, "player_name": pid, "position": pos, "position_side": "Left" if pid[:2] in ("lg", "ag") else ("Right" if pid[:2] in ("ld", "ad") else "Centre"), "formation_place": fp,
                         "minutes": 90, "shirt_number": fp, "buts": bonus, "penaltys": 0, "passes_d": 0, "xa": 0.1 + 0.05 * (idx % 2), "npxg": 0.05,
                         "tacles_tentes": 3 + bonus, "dribbles_subis": 1, "aeriens_gagnes": 2 + bonus, "aeriens_perdus": 1,
                         "tacles": 2 + bonus, "interceptions": 2 + bonus, "recuperations": 5 + bonus, "passes_avant": 10 + bonus,
                         "entrees_dernier_tiers": 3 + bonus, "relances_longues": 2 + bonus, "passes_cles": 1 + bonus, "entrees_surface": 1 + bonus,
                         "passes": 45, "passes_reussies": 38 + bonus, "controles_rates": 1, "ballons_perdus": 5, "touches": 60,
                         "dribbles": 1 + bonus, "dribbles_connus": True, "tirs_xg": True})
    jm_syn = pd.DataFrame(rows)
    actions_syn = {k: k for k in saison.ACTIONS}
    rp, xi = postes.classe(jm_syn, actions_syn, ["Premier League"], 900, rng, possession=True)
    f_best = max(xi, key=lambda f: xi[f]["total"])
    assert xi[f_best]["egalite"] is False and xi[f_best]["incertitude"] == 0.0
    for f, info in xi.items():
        assert "incertitude" in info and "egalite" in info
        if f != f_best:
            assert info["egalite"] == bool((xi[f_best]["total"] - info["total"]) < info["incertitude"])
    noms = {i: i for i in rp.index}
    ident = {i: i for i in rp.index}
    gk_df = pd.DataFrame({"club": ["C0"], "minutes": [2250], "evites": [5.0], "buts": [20], "numero": [1]}, index=["gk0"])
    app = postes.volet_application(rp, xi, gk_df, noms, ident, 1.0)
    assert app["onze"] is not None
    assert "egalite" in app["onze"]["formations"][f_best]


def test_controle_et_cache_5_2(tmp_path):
    """5.2 : controle_identites (2 matchs/jour bloquant, >3 clubs & >5500 min alertes, Messi 2014/15 accepte), defauts_saison et cle de cache."""
    import pandas as pd
    import controle, toutes
    # 1. controle_identites : Messi 2014/15 (5631 min) accepte sans alerte
    df_messi = pd.DataFrame([
        {"player_id": "m10", "player_name": "L. Messi", "date": f"2015-01-{k+1:02d}", "type": "club", "team_name": "Barcelona", "minutes": 5631 if k == 0 else 0}
        for k in range(2)
    ])
    bloq, al = controle.controle_identites(df_messi, saison_annee=2014)
    assert bloq == [] and al == []
    # 2 matchs le meme jour => bloquant ; >3 clubs => alerte
    df_bad = pd.DataFrame([
        {"player_id": "p1", "player_name": "Joueur X", "date": "2024-09-01", "type": "club", "team_name": f"C{k}", "minutes": 90}
        for k in range(4)
    ])
    bloq2, al2 = controle.controle_identites(df_bad, saison_annee=2024)
    assert len(bloq2) == 1 and len(al2) == 1
    # 2. defauts_saison : gardien exclu et sum(p1) verifie
    base_j = [{"id": f"j{k}", "nom": f"J{k}", "rang": k + 1, "buts": 5, "poste": "Forward", "p1": 1.0 / 60 if k < 60 else 0.0} for k in range(60)]
    s_ok = {"libelle": "2024/25", "en_cours": None, "candidats": 1800, "joueurs": base_j}
    assert controle.defauts_saison(s_ok, s_ok) == []
    s_gk = {**s_ok, "joueurs": [{**base_j[0], "poste": "Goalkeeper"}, *base_j[1:]]}
    assert any("gardien" in x for x in controle.defauts_saison(s_ok, s_gk))
    # 3. cle de cache toutes.py inclut schema
    assert hasattr(toutes, "SCHEMA") and toutes.SCHEMA >= 2








