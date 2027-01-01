"""Calibrage reproductible des decalages additifs par championnat (etape 3.1c).

Mesure l'ecart d'apport par 90 minutes sur les transferts consecutifs (minutes >= 900)
entre les 5 grands championnats et chaque autre ligue sur les saisons de reglage (2015-2021),
en separant les arrivees (hors Top 5 -> Top 5) et les departs (Top 5 -> hors Top 5).

Regle de conservation : un decalage n'est retenu que si l'intervalle de confiance a 95 %
exclut 0 dans les deux sens (arrivees et departs). Les autres ligues restent a 0,0.

Conclusion finale (echec de l'offset additif) : meme pour le Bresil qui passait ce filtre
statistique, les jeunes joueurs partent et progressent tandis que les anciens reviennent et
declinent ; l'age fausse donc les deux sens (comme en MLS et Arabie saoudite). Tous les
decalages additifs ont ete remis a 0,0 dans modeles/opta_reglages.json.

Usage :
    python calcul/calibre_decalage.py --brut brut
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import saison as S


def extrait_apports_ligues(brut: Path, debut: int = 2015, fin: int = 2025) -> pd.DataFrame:
    """Calcule l'apport brut (avant DECALAGE et FACTEUR) par (player_id, saison, competition)."""
    rows = []
    for yr in range(debut, fin + 1):
        jusqu_a = pd.Timestamp(f"{yr + 1}-07-31")
        rng = np.random.default_rng(42)
        fx, mt = S.calendrier(brut, yr, jusqu_a, options=S.OPTIONS)
        mt, _ = S.forces(brut, fx, mt)
        mt["Eh_brut"], mt["Ea_brut"] = mt.Eh, mt.Ea
        mt_lg = mt[(mt.saison == yr) & mt.competition.isin(S.LIGUES)].copy()
        jm = S.joueurs(brut, mt_lg, yr)
        ctx = S.contexte(mt, jm, yr, rng)
        d, _ = S.prepare(jm, ctx, yr, S.OPTIONS)
        d = d[d.poste.ne("Goalkeeper") & d.competition.isin(S.LIGUES)].copy()
        q = S.CENTRE
        att = lambda a: np.exp(q["rho"] * d[f"p_{a}_eq"] + (1 - q["rho"]) * d[f"p_{a}_ref"])
        w = q["part_xg"]
        h = 1 + q["alpha"] * d.enjeu + q["gamma"] * (d.poids_tour - 1)
        F = np.where(d.a_xg, (1 - w) * (d.npg - att("buts")) + w * (d.npxg - att("xg")), d.npg - att("buts"))
        A = S.creation(d.passes_d - att("passes"), d.xa - att("xa"), w, d.a_passes, d.a_actions)
        m_tot = d.groupby("player_id").minutes.transform("sum")
        m_act = (d.minutes * d.a_actions).groupby(d.player_id).transform("sum").clip(lower=1.0)
        ec = (m_tot / m_act).clip(1.0, 2.0)
        con_v = np.where(d.a_actions, d.constr - att("constr"), 0.0) * q["coef_construction"] * ec
        d["apport_brut"] = (F + A + con_v + q["coef_penalty"] * d.pen_net) * h
        g = d.groupby(["player_id", "competition"], as_index=False).agg(minutes=("minutes", "sum"), apport=("apport_brut", "sum"))
        g["saison"] = yr
        rows.append(g)
    return pd.concat(rows, ignore_index=True)


def _ic95(s: pd.Series) -> dict:
    n = int(len(s))
    if n == 0:
        return {"n": 0, "mean": None, "ci95": None}
    m = float(s.mean())
    se = float(s.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0
    return {"n": n, "mean": round(m, 4), "ci95": [round(m - 1.96 * se, 4), round(m + 1.96 * se, 4)]}


def _exclut_zero(ci: list[float] | None) -> bool:
    return ci is not None and (ci[0] > 0 or ci[1] < 0)


def calibre_decalages(df: pd.DataFrame, fin_reglage: int = 2021, min_minutes: float = 900.0) -> dict:
    """Construit les paires de transferts et ne retient que les ligues dont l'IC 95 % exclut 0 dans les deux sens."""
    g = df[df.minutes >= min_minutes].copy()
    g["a90"] = 90.0 * g.apport / g.minutes
    g["fac"] = g.competition.map(S.FACTEUR).fillna(1.0)
    g["a90_fac"] = g.a90 * g.fac
    g = g.sort_values(["player_id", "saison"])

    paires = []
    for pid, grp in g.groupby("player_id"):
        recs = grp.to_dict("records")
        for a, b in zip(recs, recs[1:]):
            if a["competition"] != b["competition"]:
                paires.append({
                    "pid": pid, "s1": a["saison"], "s2": b["saison"],
                    "c1": a["competition"], "c2": b["competition"],
                    "a90_1": a["a90"], "a90_2": b["a90"],
                    "af1": a["a90_fac"], "af2": b["a90_fac"],
                })
    P = pd.DataFrame(paires)
    tr = P[P.s2 <= fin_reglage]
    stats, decalages = {}, {}
    for lg in S.AUTRES.values():
        arr = tr[(tr.c1 == lg) & (tr.c2.isin(S.CINQ))]
        dep = tr[(tr.c1.isin(S.CINQ)) & (tr.c2 == lg)]
        d_arr = arr.a90_2 - arr.af1
        d_dep = dep.af2 - dep.a90_1
        ic_arr, ic_dep = _ic95(d_arr), _ic95(d_dep)
        net = _exclut_zero(ic_arr["ci95"]) and _exclut_zero(ic_dep["ci95"]) and (ic_arr["mean"] * ic_dep["mean"] < 0)
        vals = np.concatenate([(-d_arr).to_numpy(), d_dep.to_numpy()])
        dec = round(-float(vals.mean()), 4) if (net and len(vals)) else 0.0
        stats[lg] = {"arrivees_vers_top5": ic_arr, "departs_du_top5": ic_dep, "retenu": bool(net), "decalage": dec}
        decalages[lg] = dec
    return {"decalages": decalages, "stats_par_ligue": stats, "n_paires_tuning": int(len(tr))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    ap.add_argument("--sortie", type=Path, default=None)
    args = ap.parse_args()
    df = extrait_apports_ligues(args.brut)
    res = calibre_decalages(df)
    txt = json.dumps(res, indent=2, ensure_ascii=False)
    if args.sortie:
        args.sortie.write_text(txt, encoding="utf-8")
    print(txt)
