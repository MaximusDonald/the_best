"""Valeur des actions : ce que chaque action change aux chances de marquer, moins ce qu'elle change aux chances d'encaisser,
dans les dix actions suivantes (methode VAEP). Les modeles sont appris sur 2013/14-2016/17, avant toutes les saisons evaluees.

    python calcul/actions.py apprend --brut brut        une seule fois ; ecrit modeles/actions_*.txt
Source : tous les evenements avec coordonnees (pannadata, events_*.parquet). Fichiers bruts jamais republies."""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

import saison as S

HORIZON = 10
TIRS = [13, 14, 15, 16]
GARDIEN = [10, 11, 41, 52, 54, 59]
SUITE = [1, 2, 3, 7, 8, 12, 49, 50, 51, 61, 74, *TIRS, *GARDIEN]      # actions qui font avancer l'etat du jeu
CONDUITE = 100
# type simplifie : passe, dribble, tacle, interception, degagement, recuperation, perte, contre, duel aerien, faute obtenue, gardien, tir, conduite
CLASSE = {1: 0, 2: 0, 3: 1, 7: 2, 8: 3, 12: 4, 49: 5, 50: 6, 51: 6, 61: 6, 74: 7, 44: 8, 4: 9, **{k: 10 for k in GARDIEN}, **{k: 11 for k in TIRS}, CONDUITE: 12}
FAMILLE = {0: "passe", 12: "conduite", 1: "dribble", 6: "perte", 2: "defense", 3: "defense", 4: "defense", 5: "defense", 7: "defense", 8: "defense", 9: "faute"}
FAMILLES = ["passe", "conduite", "dribble", "perte", "defense", "faute", "avant_tir"]
QUAL = {"corner": "6", "coup_franc": "5", "touche": "107", "engagement": "279", "sortie_de_but": "124", "centre": "2", "tete": "3", "profondeur": "4", "penalty": "9", "csc": "28"}
MODELE = {k: S.MODELES / f"actions_{k}.txt" for k in ("marquer", "encaisser")}
ARRETES = S.MODELES / "actions_arretes.json"

def lit(brut, comp, saison):
    """Evenements d'une saison, dans l'ordre du match, phases arretees reperees."""
    col = ["match_id", "type_id", "player_id", "team_id", "minute", "second", "x", "y", "end_x", "end_y", "outcome", "period_id", "qualifier_json"]
    t = pq.read_table(S.telecharge(brut, f"events_{comp}.parquet", S.OPTA), columns=col, filters=[("season", "==", saison), ("period_id", "in", [1, 2, 3, 4]), ("type_id", "in", [*SUITE, 4, 44, 45])])
    q = t.column("qualifier_json")
    d = t.drop(["qualifier_json"]).to_pandas()
    for nom, code in QUAL.items():
        d[nom] = pc.fill_null(pc.match_substring(q, f'"{code}":'), False).to_numpy(zero_copy_only=False)
    d = d[d.team_id.notna()]
    d["t"] = d.minute * 60 + d.second
    return d.sort_values(["match_id", "period_id", "t"], kind="stable").reset_index(drop=True)

def suite(d):
    """Suite des actions, conduites de balle ajoutees. Les perdants d'un duel sont gardes a part (valeur opposee)."""
    perdant = d.type_id.eq(45) | (d.type_id.isin([4, 44]) & d.outcome.eq(0))
    p, a = d[perdant], d[~perdant].copy()
    a["ordre"] = a.index.to_numpy(float)
    bouge = a.type_id.isin([1, 2])
    a["fx"], a["fy"] = np.where(bouge, a.end_x, a.x), np.where(bouge, a.end_y, a.y)
    a.loc[a.type_id.isin(TIRS), ["fx", "fy"]] = [100.0, 50.0]
    n = a.shift(-1)
    meme = (n.match_id == a.match_id) & (n.period_id == a.period_id) & (n.team_id == a.team_id)
    long = np.hypot((n.x - a.fx) * 1.05, (n.y - a.fy) * 0.68)
    dt = n.t - a.t
    ok = meme & long.between(3, 60) & dt.between(0, 10) & ~a.type_id.isin([*TIRS, 2]) & (a.outcome.eq(1) | ~bouge) & ~n[["corner", "coup_franc", "touche", "sortie_de_but", "engagement"]].fillna(False).astype(bool).any(axis=1) & ~n.type_id.isin([44, *GARDIEN])
    c = pd.DataFrame({"match_id": a.match_id[ok], "type_id": CONDUITE, "player_id": n.player_id[ok], "team_id": a.team_id[ok], "minute": n.minute[ok], "x": a.fx[ok], "y": a.fy[ok], "fx": n.x[ok], "fy": n.y[ok], "outcome": 1,
                      "period_id": a.period_id[ok], "t": n.t[ok], "ordre": a.ordre[ok] + 0.5})
    a = pd.concat([a, c], ignore_index=True).sort_values(["match_id", "ordre"], kind="stable").reset_index(drop=True)
    for k in QUAL:
        a[k] = a[k].fillna(False).astype(bool)
    a["classe"] = a.type_id.map(CLASSE).astype(np.int8)
    a["but"] = a.type_id.eq(16) & ~a.csc
    a["contre"] = a.type_id.eq(16) & a.csc
    return a, p

def variables(a):
    m, eq, per = a.match_id.to_numpy(), a.team_id.to_numpy(), a.period_id.to_numpy()
    F = {}
    for k in range(3):
        def dec(v, vide=np.nan):
            return v if k == 0 else np.concatenate([np.full(k, vide, dtype=np.float32), np.asarray(v, dtype=np.float32)[:-k]])
        if k:
            bon = np.r_[np.zeros(k, bool), (m[k:] == m[:-k]) & (per[k:] == per[:-k])]
            sien = np.r_[np.zeros(k, bool), eq[k:] == eq[:-k]]
        else:
            bon = sien = np.ones(len(a), bool)
        tourne = lambda v: np.where(sien, v, 100 - v)
        for n, c in (("x", "x"), ("y", "y"), ("fx", "fx"), ("fy", "fy")):
            F[f"{n}{k}"] = np.where(bon, tourne(dec(a[c].to_numpy(np.float32))), np.nan).astype(np.float32)
        F[f"classe{k}"] = np.where(bon, dec(a.classe.to_numpy(np.float32)), -1).astype(np.float32)
        F[f"reussi{k}"] = np.where(bon, dec(a.outcome.to_numpy(np.float32)), -1).astype(np.float32)
        if k:
            F[f"sien{k}"] = np.where(bon, sien, -1).astype(np.float32)
            F[f"dt{k}"] = np.where(bon, a.t.to_numpy(np.float32) - dec(a.t.to_numpy(np.float32)), np.nan).clip(0, 60).astype(np.float32)
    for k in ("corner", "coup_franc", "touche", "centre", "tete", "profondeur"):
        F[k] = a[k].to_numpy(np.float32)
    dx, dy = (100 - F["fx0"]) * 1.05, (F["fy0"] - 50) * 0.68
    F["distance"] = np.hypot(dx, dy)
    F["angle"] = np.arctan2(7.32 * dx, dx ** 2 + dy ** 2 - 3.66 ** 2).astype(np.float32) % np.pi
    F["avance"] = (F["fx0"] - F["x0"]).astype(np.float32)
    # score avant l'action, vu de l'equipe
    dom = pd.Series(eq).groupby(m).transform("first").to_numpy()
    s = np.where(a.but, np.where(eq == dom, 1, -1), np.where(a.contre, np.where(eq == dom, -1, 1), 0))
    cum = pd.Series(s).groupby(m).cumsum().to_numpy() - s
    F["ecart"] = np.clip(np.where(eq == dom, cum, -cum), -3, 3).astype(np.float32)
    F["temps"] = (a.t.to_numpy(np.float32) / 60)
    return pd.DataFrame(F)

def etiquettes(a):
    m, eq = a.match_id.to_numpy(), a.team_id.to_numpy()
    marque, encaisse = np.zeros(len(a), bool), np.zeros(len(a), bool)
    but, csc = a.but.to_numpy(), a.contre.to_numpy()
    for k in range(HORIZON):
        n = len(a) - k
        j = slice(k, None)
        ok = m[:n] == m[j]
        sien = eq[:n] == eq[j]
        marque[:n] |= ok & ((but[j] & sien) | (csc[j] & ~sien))
        encaisse[:n] |= ok & ((but[j] & ~sien) | (csc[j] & sien))
    return marque, encaisse

def arret(a):
    """Type de reprise : 0 jeu courant, 1 corner, 2 coup franc, 3 touche, 4 sortie de but ou engagement ; et zone."""
    r = np.select([a.corner, a.coup_franc, a.touche, a.sortie_de_but | a.engagement], [1, 2, 3, 4], 0)
    return r, np.clip(a.x // 10, 0, 9).astype(int) * 5 + np.clip(a.y // 20, 0, 4).astype(int)

def valeurs(a, M, table):
    """Valeur de chaque action. Une phase arretee est comparee a la moyenne des memes phases, pour ne pas avantager celui qui les tire."""
    X = variables(a)
    P, Q = M["marquer"].predict(X, num_threads=2), M["encaisser"].predict(X, num_threads=2)
    m, eq, per = a.match_id.to_numpy(), a.team_id.to_numpy(), a.period_id.to_numpy()
    sien = np.r_[False, eq[1:] == eq[:-1]]
    p0, q0 = np.r_[0.0, P[:-1]], np.r_[0.0, Q[:-1]]
    p, q = np.where(sien, p0, q0), np.where(sien, q0, p0)
    r, z = arret(a)
    T = np.array(table)
    suivi = np.r_[False, (m[1:] == m[:-1]) & (per[1:] == per[:-1]) & (a.t.to_numpy()[1:] - a.t.to_numpy()[:-1] <= 25) & ~(a.but | a.contre).to_numpy()[:-1]]
    repris = (r > 0) | ~suivi
    p, q = np.where(repris, T[r, z, 0], p), np.where(repris, T[r, z, 1], q)
    v = (P - p) - (Q - q)
    v[a.classe.to_numpy() >= 10] = np.where(a.classe.to_numpy()[a.classe.to_numpy() >= 10] == 12, v[a.classe.to_numpy() >= 10], 0.0)     # ni tirs ni gardiens
    return v, P, Q

def par_joueur(brut, comp, saison, M, table):
    d = lit(brut, comp, saison)
    if d.empty:
        return pd.DataFrame()
    a, perdants = suite(d)
    a["v"], a["P"], a["Q"] = valeurs(a, M, table)
    a["famille"] = a.classe.map(FAMILLE)
    # progression : passes et conduites, sauf l'action juste avant un tir de son equipe (deja dans la creation ou la finition)
    m, eq, tir = a.match_id.to_numpy(), a.team_id.to_numpy(), a.classe.eq(11).to_numpy()
    avant = np.zeros(len(a), bool)
    avant[:-1] = tir[1:] & (m[1:] == m[:-1]) & (eq[1:] == eq[:-1])
    porte = a.classe.eq(12).to_numpy()
    avant[:-1] |= avant[1:] & porte[1:] & (m[1:] == m[:-1]) & (eq[1:] == eq[:-1])      # passe, conduite, tir
    a.loc[avant & a.classe.isin([0, 12]).to_numpy(), "famille"] = "avant_tir"
    # perdant d'un duel : valeur opposee a celle du gagnant (meme match, meme moment, autre equipe)
    g = a[a.classe.isin([1, 8, 9]) & a.outcome.eq(1)][["match_id", "t", "team_id", "v", "classe"]]
    j = perdants.reset_index().merge(g, on=["match_id", "t"], suffixes=("", "_g"))
    j = j[j.team_id != j.team_id_g].drop_duplicates("index")
    j = pd.DataFrame({"match_id": j.match_id, "player_id": j.player_id, "v": -j.v, "famille": np.where(j.type_id == 4, "faute", "defense"), "fx": 0.0})
    x = pd.concat([a[a.famille.notna()][["match_id", "player_id", "v", "famille"]], j[["match_id", "player_id", "v", "famille"]]])
    x = x[x.player_id.notna()].groupby(["match_id", "player_id", "famille"]).v.sum().unstack(fill_value=0.0).reindex(columns=FAMILLES, fill_value=0.0)
    return x.reset_index()

def charge():
    return {k: lgb.Booster(model_str=f.read_text(encoding="utf-8").replace("\r\n", "\n")) for k, f in MODELE.items()}, json.loads(ARRETES.read_text())

def saison_complete(brut, mt, s):
    """Valeur des actions par joueur et par match, pour tous les matchs joues de la saison s."""
    M, table = charge()
    fx = mt[(mt.saison == s) & mt.home_score.notna()]
    out = [par_joueur(brut, cp, sa, M, table) for cp, sa in fx[["code", "season"]].drop_duplicates().itertuples(index=False)]
    x = pd.concat([o for o in out if len(o)], ignore_index=True)
    return x[x.match_id.isin(set(fx.match_id))].drop_duplicates(["match_id", "player_id"])

# ---------- attendu d'un joueur : ses postes, son equipe, son adversaire ----------
ATTENDU = S.MODELES / "actions_attendu.json"
L0 = 1.4                                                      # buts attendus d'une equipe moyenne

def apprend_attendu(v, minutes, postes, leq, ladv):
    """Valeur moyenne par 90 minutes de chaque poste, et sa pente selon la force des deux equipes."""
    out, m = {}, minutes / 90
    for p in sorted(set(postes) - {"", "Goalkeeper"}):
        q = (postes == p) & (minutes > 0)
        X = np.column_stack([np.ones(q.sum()), leq[q] - L0, ladv[q] - L0]) * np.sqrt(m[q])[:, None]
        out[p] = np.linalg.solve(X.T @ X, X.T @ (v[q] / np.sqrt(m[q]))).round(5).tolist()
    out["inconnu"] = np.mean([k for k in out.values()], axis=0).round(5).tolist()
    return out

def attendu(d, parts, coefs):
    """Moitie equipe reelle, moitie equipe moyenne, comme pour les buts et les passes."""
    leq, ladv = 0.5 * (d.lam_eq + d.lam_ref).to_numpy() - L0, 0.5 * (d.lam_adv + d.lam_adv_ref).to_numpy() - L0
    e = np.zeros(len(d))
    for p in parts:
        a, b, c = coefs.get(p, [0.0, 0.0, 0.0])
        e += parts[p].to_numpy() * (a + b * leq + c * ladv)
    return e * d.minutes.to_numpy() / 90

def progression(brut, mt, jm, ctx):
    """Passes et conduites de chaque joueur sur la saison, au-dessus de ce que font ses postes. Information seulement : hors du score."""
    x = saison_complete(brut, mt, int(mt.saison.iloc[0]))
    x["v"] = x.passe + x.conduite
    d = jm.join(ctx[["lam_eq", "lam_adv", "lam_ref", "lam_adv_ref"]])
    d["couvert"] = d.match_id.isin(x.match_id)
    d["v"] = d.merge(x[["match_id", "player_id", "v"]], on=["match_id", "player_id"], how="left").v.fillna(0).to_numpy()
    b = d.poste.ne("Goalkeeper") & d.couvert
    e = d.v - attendu(d, S.melange(jm), json.loads(ATTENDU.read_text()))
    f = e[b].groupby(d.competition[b]).sum() / (d.minutes[b].groupby(d.competition[b]).sum() + 20000)
    v = (e - d.competition.map(f).fillna(0) * d.minutes) * d.competition.map(S.FACTEUR).fillna(1.0)
    return v[b].groupby(d.player_id[b]).sum()

def apprend(brut, saisons=("2013-2014", "2014-2015", "2015-2016", "2016-2017"), part=0.22):
    rng, XX, YY = np.random.default_rng(42), [], []
    for comp in list(S.L5)[:5]:
        for sa in saisons:
            a, _ = suite(lit(brut, comp, sa))
            y = etiquettes(a)
            k = rng.random(len(a)) < part
            r, z = arret(a)
            XX.append(variables(a)[k])
            YY.append(pd.DataFrame({"m": y[0][k], "e": y[1][k], "r": r[k], "z": z[k], "match": pd.factorize(a.match_id)[0][k]}))
            print(comp, sa, len(a), round(y[0].mean(), 4), round(y[1].mean(), 4), flush=True)
    X, Y = pd.concat(XX, ignore_index=True), pd.concat(YY, ignore_index=True)
    val = (Y.match % 10 == 0).to_numpy()
    P = {}
    for k, c in (("marquer", "m"), ("encaisser", "e")):
        d = lgb.Dataset(X[~val], Y[c][~val])
        b = lgb.train({"objective": "binary", "learning_rate": 0.08, "num_leaves": 63, "min_data_in_leaf": 500, "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 5, "seed": 42, "num_threads": 2, "verbose": -1},
                      d, 400, valid_sets=[lgb.Dataset(X[val], Y[c][val], reference=d)], callbacks=[lgb.early_stopping(25), lgb.log_evaluation(50)])
        b.save_model(str(MODELE[k]), num_iteration=b.best_iteration)
        P[c] = b.predict(X, num_iteration=b.best_iteration)
    T = np.zeros((5, 50, 2))
    for i, c in enumerate(("m", "e")):
        g = pd.DataFrame({"r": Y.r, "z": Y.z, "p": P[c]}).groupby(["r", "z"]).p.agg(["sum", "size"])
        tot = pd.DataFrame({"r": Y.r, "p": P[c]}).groupby("r").p.mean()
        for (r, z), x in g.iterrows():
            T[int(r), int(z), i] = (x["sum"] + 50 * tot[r]) / (x["size"] + 50)
    ARRETES.write_text(json.dumps(T.round(5).tolist()))

if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("quoi", choices=["apprend"])
    a.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    apprend(a.parse_args().brut)
