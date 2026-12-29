"""Calibrage hierarchique des facteurs de ligue (FACTEUR) par les transferts inter-championnats (AG-5).

Estime l'ecart de difficulte delta_L entre chaque championnat et la moyenne des 5 grands championnats
par regression Ridge sur les joueurs ayant >= 900 minutes avant et apres changement de ligue.
"""
import numpy as np
import pandas as pd


def calibre_facteurs_transferts(apports_ligues: pd.DataFrame, cinq: list[str], min_minutes: float = 900.0, reg: float = 5.0) -> dict[str, dict]:
    """apports_ligues : colonnes [player_id, saison, competition, minutes, apport].
    Retourne {competition: {"delta_10m": float, "facteur": float, "n_paires": int}}.
    """
    if apports_ligues.empty:
        return {}
    g = (
        apports_ligues.groupby(["player_id", "saison", "competition"], as_index=False)
        .agg(minutes=("minutes", "sum"), apport=("apport", "sum"))
    )
    g = g[g.minutes >= min_minutes].copy()
    g["apport_10m"] = 900.0 * g.apport / g.minutes

    # Paires de transferts consecutifs d'un meme joueur entre deux ligues distinctes
    g = g.sort_values(["player_id", "saison"])
    paires = []
    for pid, grp in g.groupby("player_id"):
        rows = grp.to_dict("records")
        for a, b in zip(rows, rows[1:]):
            if a["competition"] != b["competition"]:
                w = min(a["minutes"], b["minutes"]) / 1800.0
                paires.append((a["competition"], b["competition"], b["apport_10m"] - a["apport_10m"], float(np.clip(w, 0.25, 2.0))))

    if not paires:
        return {}

    ligues = sorted({l for a, b, _, _ in paires for l in (a, b)})
    idx = {l: i for i, l in enumerate(ligues)}
    K, n = len(ligues), len(paires)
    X = np.zeros((n, K))
    y = np.zeros(n)
    w = np.zeros(n)
    for row, (l1, l2, diff, wt) in enumerate(paires):
        X[row, idx[l1]] = -1.0
        X[row, idx[l2]] = 1.0
        y[row] = diff
        w[row] = wt

    # Contrainte douce ancrant la moyenne des 5 grands championnats a 0
    top5_idx = [idx[l] for l in cinq if l in idx]
    XW = X * w[:, None]
    A = XW.T @ X + reg * np.eye(K)
    if top5_idx:
        c = np.zeros(K)
        c[top5_idx] = 1.0 / len(top5_idx)
        A += 1000.0 * np.outer(c, c)
    delta = np.linalg.solve(A, XW.T @ y)

    counts = {l: sum(1 for a, b, _, _ in paires if a == l or b == l) for l in ligues}
    out = {}
    for l, i in idx.items():
        d = float(delta[i])
        # Un joueur qui part vers une ligue plus faible (delta > 0) y produit +d buts/10m en plus -> facteur = exp(-0.5 * max(0, d))
        fac = 1.0 if l in cinq else float(np.clip(np.exp(-0.5 * max(0.0, d)), 0.35, 1.0))
        out[l] = {"delta_10m": round(d, 4), "facteur": round(fac, 3), "n_paires": counts[l]}
    return out
