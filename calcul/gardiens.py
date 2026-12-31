"""Evaluation des gardiens de but en unites de buts evites/ajoutes (AG-3).

Quatre volets orthogonaux, exprimes en buts au-dessus d'un gardien moyen dans la meme situation :
  1. Arrets dans le jeu (GSAA hors penaltys : xGOT_recale - buts_hors_pen_csc, ou repli sur saves)
  2. Penaltys subis (0.76 * penaltyFaced - penGoalsConceded)
  3. Domination de la surface, balayage (sweeper) et erreurs directes
  4. Relance et construction (xpass_overperformance + chain_xg)
"""
import numpy as np
import pandas as pd

P_PENALTY = 0.76
PRIOR_PEN = 10.0


def _penaltys_gardien(tirs_df, jm_gk):
    """Valeur attendue de chaque penalty subi ajustee au taux de reussite historique (leave-one-match-out) du tireur."""
    if tirs_df is None or tirs_df.empty or jm_gk.empty:
        return pd.DataFrame(columns=["match_id", "player_id", "gk_pen_tirs"])
    p = tirs_df[tirs_df.pen].copy()
    if p.empty:
        return pd.DataFrame(columns=["match_id", "player_id", "gk_pen_tirs"])
    buts = p.is_goal.fillna(False).astype(float)
    tot_b = buts.groupby(p.player_id).transform("sum")
    tot_n = buts.groupby(p.player_id).transform("count")
    m_b = buts.groupby([p.match_id, p.player_id]).transform("sum")
    m_n = buts.groupby([p.match_id, p.player_id]).transform("count")
    p["p_tireur"] = (PRIOR_PEN * P_PENALTY + (tot_b - m_b)) / (PRIOR_PEN + (tot_n - m_n))
    p["net"] = p["p_tireur"] - buts
    agg = p.groupby(["match_id", "team_id"], as_index=False).net.sum().rename(columns={"team_id": "tireur", "net": "gk_pen_tirs"})
    g = jm_gk[["match_id", "team_id", "player_id", "minutes"]].merge(agg, on="match_id", how="inner")
    g = g[g.tireur.ne(g.team_id)].copy()
    if g.empty:
        return pd.DataFrame(columns=["match_id", "player_id", "gk_pen_tirs"])
    tot_min = jm_gk.groupby(["match_id", "team_id"], as_index=False).minutes.sum().rename(columns={"minutes": "_tot_min"})
    g = g.merge(tot_min, on=["match_id", "team_id"], how="left")
    g["gk_pen_tirs"] *= (g.minutes / g["_tot_min"].clip(lower=1.0)).clip(0.0, 1.0)
    return g.groupby(["match_id", "player_id"], as_index=False).gk_pen_tirs.sum()


def _tirs_gardien(tirs_df, jm_gk):
    """Agrege les tirs cadres hors penalty et hors CSC subis par chaque gardien dans chaque match."""
    if tirs_df is None or tirs_df.empty or jm_gk.empty:
        return pd.DataFrame(columns=["match_id", "player_id", "xgot_hors_pen", "buts_hors_pen"])
    t = tirs_df[~tirs_df.csc & ~tirs_df.pen & (tirs_df.xgot.fillna(0.0) > 0.0)].copy()
    if t.empty:
        return pd.DataFrame(columns=["match_id", "player_id", "xgot_hors_pen", "buts_hors_pen"])
    agg = t.groupby(["match_id", "team_id"], as_index=False).agg(
        xgot_hors_pen=("xgot", "sum"),
        buts_hors_pen=("is_goal", "sum"),
    ).rename(columns={"team_id": "tireur"})
    g = jm_gk[["match_id", "team_id", "player_id", "minutes"]].merge(agg, on="match_id", how="left")
    g = g[g.tireur.ne(g.team_id)].copy()
    # Si un gardien a joue moins de 90 min (remplacement/expulsion), proratise sur sa part de match
    tot_min = jm_gk.groupby(["match_id", "team_id"], as_index=False).minutes.sum().rename(columns={"minutes": "_tot_min"})
    g = g.merge(tot_min, on=["match_id", "team_id"], how="left")
    part = (g.minutes / g["_tot_min"].clip(lower=1.0)).clip(0.0, 1.0)
    g["xgot_hors_pen"] *= part
    g["buts_hors_pen"] *= part
    return g.groupby(["match_id", "player_id"], as_index=False)[["xgot_hors_pen", "buts_hors_pen"]].sum()


def prepare_gardiens(jm, ctx, tirs_df, s, fac_map, poids_tour_fn, xg_tournois, ligues):
    """Construit la table match-par-match des 4 volets gardien en unites de buts (sans poids de match)."""
    gk = jm[jm.poste == "Goalkeeper"].copy()
    if gk.empty:
        return gk
    gk["enjeu"] = ctx.loc[gk.index, "enjeu"].to_numpy()
    gk["lam_adv"] = ctx.loc[gk.index, "lam_adv"].to_numpy()
    gk["poids_tour"] = [1.0 if c in ligues else poids_tour_fn(c, t) for c, t in zip(gk.competition, gk.tour)]
    gk["a_xg"] = gk.competition.isin(ligues) | np.array([(c, s) in xg_tournois for c in gk.competition]) | gk.tirs_xg.fillna(False).to_numpy(bool)

    tg = _tirs_gardien(tirs_df, gk)
    gk = gk.merge(tg, on=["match_id", "player_id"], how="left")

    # 1. Shot-stopping : priorite a xGOT - buts par match (hors penaltys/CSC), sinon GSAA exact, sinon repli saves vs lam_adv
    has_gsaa = gk.gsaa.notna() & (gk.gsaa_minutes.fillna(0) > 0)
    has_xgot = gk.xgot_hors_pen.notna() & gk.tirs_xg.fillna(False).to_numpy(bool)
    gk["has_shot_events"] = gk.match_id.isin(set(tirs_df.match_id)) if tirs_df is not None and not tirs_df.empty else False
    gk["has_xgot_coverage"] = has_xgot
    gk["source_gsaa"] = np.where(has_xgot, "xgot", np.where(has_gsaa, "gsaa", "repli"))
    saves = gk.get("saves", pd.Series(0.0, index=gk.index)).fillna(0.0)
    conceded = gk.get("goalsConceded", pd.Series(0.0, index=gk.index)).fillna(0.0)
    pen_conc = gk.get("penGoalsConceded", pd.Series(0.0, index=gk.index)).fillna(0.0)
    own_conc = gk.get("ownGoalsConceded", pd.Series(0.0, index=gk.index)).fillna(0.0)
    buts_jeu = (conceded - pen_conc - own_conc).clip(lower=0.0)

    # Repli sans xGOT : valeur attendue des buts encaisses proportionnelle a lam_adv * minutes / 90 (sans bonus clean sheet)
    att_buts = gk.lam_adv * (gk.minutes.clip(1, 130) / 90.0) * 0.88
    arrets_repli = (att_buts - buts_jeu) * 0.65 + 0.04 * saves
    arrets_xgot = gk.xgot_hors_pen.fillna(0.0) - gk.buts_hors_pen.fillna(0.0)
    # GSAA dans xmetrics inclut parfois les penaltys ; on ajuste si penaltyFaced > 0
    arrets_gsaa = gk.gsaa.fillna(0.0)
    gk["gk_arrets"] = np.where(has_xgot, arrets_xgot, np.where(has_gsaa, arrets_gsaa, arrets_repli))

    # Centrage leave-one-player-out par competition sur les arrets
    q = gk.groupby(["competition", "player_id"]).gk_arrets.sum()
    m_min = gk.groupby(["competition", "player_id"]).minutes.sum()
    tot_a = q.groupby(level=0).sum()
    tot_m = m_min.groupby(level=0).sum()
    idx = pd.MultiIndex.from_frame(gk[["competition", "player_id"]])
    lui_a = q.reindex(idx).fillna(0.0).to_numpy()
    lui_m = m_min.reindex(idx).fillna(0.0).to_numpy()
    moy_comp = (tot_a.reindex(gk.competition).fillna(0.0).to_numpy() - lui_a) / np.maximum(tot_m.reindex(gk.competition).fillna(0.0).to_numpy() - lui_m, 900.0)
    gk["gk_arrets"] = gk["gk_arrets"] - moy_comp * gk.minutes

    # 2. Penaltys subis (ajustes a l'efficacite du tireur si present dans tirs_df, sinon 0.76)
    pen_faced = gk.get("penaltyFaced", pd.Series(0.0, index=gk.index)).fillna(0.0)
    pg = _penaltys_gardien(tirs_df, gk)
    gk = gk.merge(pg, on=["match_id", "player_id"], how="left")
    gk["gk_penaltys"] = gk["gk_pen_tirs"].astype(float).fillna(P_PENALTY * pen_faced - pen_conc).astype(float)

    # 3. Surface, balayage & erreurs directes (centres sur l'exposition lam_adv * minutes)
    claims = gk.get("goodHighClaim", pd.Series(0.0, index=gk.index)).fillna(0.0) - gk.get("crossNotClaimed", pd.Series(0.0, index=gk.index)).fillna(0.0)
    sweeps = gk.get("accurateKeeperSweeper", pd.Series(0.0, index=gk.index)).fillna(0.0)
    smother = gk.get("gkSmother", pd.Series(0.0, index=gk.index)).fillna(0.0)
    err_goal = gk.get("errorLeadToGoal", pd.Series(0.0, index=gk.index)).fillna(0.0)
    err_shot = gk.get("errorLeadToShot", pd.Series(0.0, index=gk.index)).fillna(0.0)
    pen_conc_foul = gk.get("penaltyConceded", pd.Series(0.0, index=gk.index)).fillna(0.0)
    surf_brut = 0.015 * claims + 0.02 * sweeps + 0.03 * smother - 0.85 * err_goal - 0.12 * err_shot - 0.38 * pen_conc_foul
    exp_m = (gk.lam_adv * gk.minutes).clip(lower=1.0)
    taux_surf = surf_brut.sum() / max(exp_m.sum(), 1.0)
    gk["gk_surface"] = surf_brut - taux_surf * exp_m

    # 4. Relance & construction du gardien
    xpass = gk.get("xpass_overperformance", pd.Series(0.0, index=gk.index)).fillna(0.0)
    chain = np.maximum(0.0, gk.get("chain_xg", pd.Series(0.0, index=gk.index)).fillna(0.0))
    rel_brut = 0.02 * xpass + 0.04 * chain
    taux_rel = rel_brut.sum() / max(gk.minutes.sum(), 1.0)
    gk["gk_relance"] = rel_brut - taux_rel * gk.minutes

    gk["fac"] = gk.competition.map(fac_map).fillna(1.0)
    return gk


def score_gardiens(gk, mini, tirages, rng, intervalles, centre, ligues=None):
    """Calcule le classement au merite et les 10 000 tirages Monte-Carlo des gardiens eligibles."""
    if gk.empty:
        return pd.DataFrame(), gk, 0.0
    mn = gk.groupby("player_id").minutes.sum()
    ids = list(mn.index[mn >= mini])
    if not ids:
        return pd.DataFrame(), gk, 0.0

    d = gk[gk.player_id.isin(ids)].sort_values("date").reset_index(drop=True)
    pos = {i: a for a, i in enumerate(ids)}
    k = len(ids)
    code = d.player_id.map(pos).to_numpy()
    mins = d.minutes.to_numpy(float)
    enj, tr, fac = d.enjeu.to_numpy(float), d.poids_tour.to_numpy(float) - 1.0, d.fac.to_numpy(float)
    arr, pen, surf, rel = [d[c].to_numpy(float) for c in ("gk_arrets", "gk_penaltys", "gk_surface", "gk_relance")]

    def par_match(q, w8):
        h = fac * w8 * (1.0 + q["alpha"] * enj + q["gamma"] * tr)
        return [arr * h, pen * q["coef_penalty"] * h, surf * h, rel * h]

    V = par_match(centre, np.ones(len(d)))
    # La note du gardien repose uniquement sur les arrets ; penaltys, surface et relance sont affiches separement.
    d["apport"] = V[0]
    T = [np.bincount(code, v, k) for v in V]
    total = T[0]
    score = total - total.mean()

    rangs = np.empty((tirages, k), np.int16)
    for t in range(tirages):
        q = {u: rng.uniform(*w) for u, w in intervalles.items()}
        a_ = np.bincount(code, par_match(q, rng.poisson(1, len(d)))[0], k)
        rangs[t, np.argsort(-(a_ - a_.mean()))] = np.arange(1, k + 1)

    g = d.groupby("player_id")
    ligue_mask = d.competition.isin(ligues) if ligues is not None else d.type.eq("club")
    t_gk = pd.DataFrame({
        "poste": "Goalkeeper",
        "championnat": d[ligue_mask].groupby("player_id").competition.last().reindex(ids),
        "minutes": g.minutes.sum().reindex(ids),
        "matchs": g.match_id.nunique().reindex(ids),
        "arrets": T[0],
        "penaltys_gk": T[1],
        "surface": T[2],
        "relance": T[3],
        "score": score,
        "p1_poste": (rangs == 1).mean(0),
        "p3_poste": (rangs <= 3).mean(0),
        "p10_poste": (rangs <= 10).mean(0),
        "r_bas": np.percentile(rangs, 5, axis=0, method="nearest"),
        "r_haut": np.percentile(rangs, 95, axis=0, method="nearest"),
    }, index=ids).sort_values("score", ascending=False)
    t_gk["rang_poste"] = np.arange(1, k + 1)
    return t_gk, d, float(total.mean())
