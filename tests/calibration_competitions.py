"""Condition de V3.1-C : reel / attendu par competition, tous joueurs de champ, neuf saisons reunies. python tests/calibration_competitions.py --brut brut"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "calcul"))
import numpy as np, pandas as pd
import saison as S
a = argparse.ArgumentParser(); a.add_argument("--brut", type=Path, default=S.RACINE / "brut"); brut = a.parse_args().brut
P = []
for s in range(2017, 2026):
    fx, mt = S.calendrier(brut, s, pd.Timestamp(s + 1, 8, 31), S.OPTIONS)
    mt = S.forces(brut, fx, mt[(mt.saison == s) & mt.home_score.notna()].reset_index(drop=True))[0].dropna(subset=["Eh_c", "Ea_c"])
    jm = S.joueurs(brut, mt, s)
    d = S.prepare(jm, S.contexte(mt, jm, s, None), s, S.OPTIONS)[0]
    z = d[d.poste.ne("Goalkeeper")]
    for reel, k in {"npg": "buts", "npxg": "xg", "passes_d": "passes", "xa": "xa"}.items():
        y = z[z.a_xg] if k in ("xg", "xa") else z
        P.append(pd.DataFrame({"competition": y.competition, "mesure": k, "reel": y[reel].fillna(0), "attendu": np.exp(y[f"p_{k}_eq"])}).groupby(["competition", "mesure"]).sum())
    print(s, flush=True)
g = pd.concat(P).groupby(level=[0, 1]).sum()
x = (g.reel / g.attendu).unstack()
print(x.loc[S.LIGUES + ["Ligue des champions"]].round(3).to_string())
c = x.loc[S.CINQ + ["Ligue des champions"]]
print("Condition 0,95 a 1,05 :", "remplie" if c.min().min() >= 0.95 and c.max().max() <= 1.05 else "MANQUEE")
