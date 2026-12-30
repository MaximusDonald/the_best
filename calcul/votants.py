"""Modele des votants v2 : quels criteres expliquent la part de votes de chaque joueur au Ballon d'Or.

Les tableaux viennent de calcul/saison.py (tous les joueurs evalues). Les votes et le palmares viennent du depot."""
import json, re
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import palmares as PAL
from saison import AUTRES, CINQ, DONNEES, LIGUES, MODELES, RACINE, nom_complet, norm

EDITIONS = [2017, 2018, 2020, 2021, 2022, 2023, 2024, 2025]     # annee de debut de saison ; pas de Ballon d'Or 2020
V1 = ["merite", "buts_10", "passes_10", "titre_championnat", "coupe_nationale", "ligue_des_champions", "triple", "matchs_elim_C1", "matchs_elim_selection", "coupe_du_monde", "titre_continental",
      "prix_meilleur_joueur", "meilleur_buteur", "meilleur_passeur", "renommee", "elo_club", "defenseur", "milieu"]
NOUVEAUX = ["saison_vide", "prix_championnat", "joueur_uefa", "petite_coupe_europe", "record", "est_gardien"]
CONNUS = json.loads((MODELES / "joueurs_opta.json").read_text(encoding="utf-8"))

def ressemble(a, b, seuil=0.85):
    a, b = sorted((norm(a).split(), norm(b).split()), key=len)
    return bool(a) and len(a) >= min(2, len(b)) and all(max(SequenceMatcher(None, x, y).ratio() for y in b) >= seuil for x in a)

def votes():
    v = pd.read_csv(RACINE / "donnees" / "votes_ballon_dor.csv")
    v["s"] = v.saison.astype(str).str[:4].astype(int)
    return {s: dict(zip(x.joueur, x.points)) for s, x in v.groupby("s")}

def tableau(o, s, precedent):
    """Les criteres de chaque joueur evalue. precedent : votes de l'edition d'avant."""
    t, d, jm, M = o["t"], o["d"], o["jm"], o["matchs"]
    u = jm.drop_duplicates("player_id", keep="last").set_index("player_id").reindex(t.index)
    noms = pd.Series([CONNUS[i]["nom"] if i in CONNUS else nom_complet(a, b) for i, a, b in zip(t.index, u.player_name, u.first_name)], index=t.index)
    longs = u.first_name.fillna("") + " " + u.last_name.fillna("")
    manquants = []
    def trouve(n, note=False):
        k = [i for i in t.index if norm(noms[i]) == norm(n)] or [i for i in t.index if ressemble(n, noms[i]) or (len(norm(n).split()) > 1 and ressemble(n, longs[i], 0.95))]
        if not k and note:
            manquants.append(n)
        return max(k, key=lambda i: t.score[i]) if k else None
    ensemble = lambda L: {trouve(n, True) for n in L} - {None}
    L_ = M[M.competition.isin(CINQ)]                         # pour les votants, un titre au Portugal ou aux Pays-Bas evite la saison vide, sans plus
    clubs = pd.concat([L_[["home_team_id", "home_team"]].set_axis(["i", "n"], axis=1), L_[["away_team_id", "away_team"]].set_axis(["i", "n"], axis=1)]).drop_duplicates("i").set_index("i").n
    par = d[d.type == "club"].groupby(["player_id", "team_id"]).minutes.sum()
    par = par[par >= 450].reset_index()
    def joueurs_de(cles):
        ids = set()
        for c in cles:
            q = {i for i, n in clubs.items() if re.search(c, norm(n))}
            assert len(q) <= 1, (s, c, [clubs[i] for i in q])
            ids |= q
        return t.index.isin(par[par.team_id.isin(ids)].player_id).astype(float)
    tous_clubs = {**dict(zip(M.home_team_id, M.home_team)), **dict(zip(M.away_team_id, M.away_team))}
    X = pd.DataFrame(index=t.index)
    X["merite"] = (t.score - t.score.mean()) / t.score.std()
    X["buts_10"], X["passes_10"] = t.buts / 10, t.passes / 10
    champ = {}
    for cp in LIGUES:
        x = M[(M.competition == cp) & M.home_score.notna()]
        if x.empty:
            continue
        h = np.where(x.home_score > x.away_score, 3, np.where(x.home_score == x.away_score, 1, 0))
        c = pd.concat([pd.DataFrame({"i": x.home_team_id, "p": h, "d": x.home_score - x.away_score}), pd.DataFrame({"i": x.away_team_id, "p": np.where(h == 3, 0, np.where(h == 1, 1, 3)), "d": x.away_score - x.home_score})]).groupby("i").mean()
        champ[cp] = c.sort_values(["p", "d"]).index[-1]
    X["titre_championnat"] = t.index.isin(par[par.team_id.isin([champ[c] for c in CINQ if c in champ])].player_id).astype(float)
    X["coupe_nationale"], X["ligue_des_champions"], X["petite_coupe_europe"] = joueurs_de(PAL.COUPES[s]), joueurs_de([PAL.C1[s]]), joueurs_de([c for c in PAL.EUROPE[s] if any(re.search(c, norm(n)) for n in clubs)])
    X["triple"] = X.titre_championnat * X.coupe_nationale * X.ligue_des_champions
    compte = lambda q, n: q.groupby("player_id").size().reindex(t.index).fillna(0) / n
    X["matchs_elim_C1"] = compte(d[(d.competition == "Ligue des champions") & (d.tour >= 1)], 7)
    sel = d[d.type == "selection"].assign(e=lambda q: q.team_name.map(norm))
    X["matchs_elim_selection"] = compte(sel[sel.tour >= 1], 4)
    gagne = lambda cp: t.index.isin(sel[(sel.competition == cp) & sel.e.str.contains(PAL.SELECTIONS[s][cp])].player_id) if cp in PAL.SELECTIONS.get(s, {}) else np.zeros(len(t), bool)
    X["coupe_du_monde"] = gagne("FIFA World Cup").astype(float)
    X["titre_continental"] = np.any([gagne(c) for c in ("UEFA Euro", "Copa America", "African Cup of Nations")], axis=0).astype(float)
    bl = d[d.competition.isin(CINQ)].groupby("player_id")[["buts", "passes_d"]].sum().reindex(t.index).fillna(0)
    X["meilleur_buteur"], X["meilleur_passeur"] = (bl.buts == bl.buts.max()).astype(float), (bl.passes_d == bl.passes_d.max()).astype(float)
    X["renommee"] = 0.0
    for n, v in precedent.items():
        i = trouve(n)
        if i is not None:
            X.loc[i, "renommee"] = np.sqrt(v / max(precedent.values()))
    i = M.set_index("match_id")
    cl = d[(d.type == "club") & d.competition.isin([*LIGUES, "Ligue des champions"])]
    niveau = pd.Series(np.where(cl.domicile, cl.match_id.map(i.Eh_c), cl.match_id.map(i.Ea_c)), index=cl.index)
    X["elo_club"] = (niveau.groupby(cl.player_id).mean().reindex(t.index) - niveau.mean()).fillna(0) / 100
    X["defenseur"], X["milieu"], X["est_gardien"] = (t.poste == "Defender").astype(float), (t.poste == "Midfield").astype(float), (t.poste == "Goalkeeper").astype(float)
    dans = lambda L: X.index.isin(ensemble(L)).astype(float)
    X["prix_meilleur_joueur"], X["prix_championnat"], X["joueur_uefa"], X["record"], buteur = dans(PAL.TOURNOI[s]), dans(PAL.CHAMPIONNAT[s]), dans(PAL.UEFA.get(s, [])), dans(PAL.RECORDS.get(s, [])), dans(PAL.BUTEURS[s])
    titre = X[["titre_championnat", "coupe_nationale", "ligue_des_champions", "petite_coupe_europe", "coupe_du_monde", "titre_continental"]].max(axis=1)
    titre = np.maximum(titre, t.index.isin(par[par.team_id.isin([champ[c] for c in AUTRES.values() if c in champ])].player_id))
    X["saison_vide"] = ((titre == 0) & (buteur == 0) & (X.record == 0)).astype(float)
    return X, noms, trouve, {"champions": {k: tous_clubs[v] for k, v in champ.items()}, "manquants": sorted(set(manquants))}

def jeu(o, s, V, precedent):
    X, noms, trouve, info = tableau(o, s, precedent)
    y, absents, nommes = pd.Series(0.0, index=X.index), {}, []
    for n, v in V[s].items():
        i = trouve(n)
        if i is None:
            absents[n] = v
        else:
            y[i] = v
            nommes.append(i)
    return {"X": X, "y": y, "noms": noms, "trouve": trouve, "nommes": nommes, "absents": absents, **info}

def part(X, b):
    z = X @ b
    p = np.exp(z - z.max())
    return p / p.sum()

def apprend(D, S, cols, reg):
    A = [(D[s]["X"][cols].to_numpy(float), (D[s]["y"] / D[s]["y"].sum()).to_numpy()) for s in S]
    def f(b):
        L, G = reg * b @ b, 2 * reg * b
        for X, y in A:
            z = X @ b
            m = z.max()
            q = z - m - np.log(np.exp(z - m).sum())
            L, G = L - y @ q / len(A), G + X.T @ (np.exp(q) - y) / len(A)
        return L, G
    return minimize(f, np.zeros(len(cols)), jac=True, method="L-BFGS-B").x

def note(D, s, cols, b):
    y, p = D[s]["y"].to_numpy(), part(D[s]["X"][cols].to_numpy(float), b)
    ordre = np.argsort(-p)
    return {"entropie": float(-(y / y.sum()) @ np.log(p + 1e-12)), "top10": len(set(ordre[:10]) & set(np.argsort(-y)[:10])), "rang_vainqueur": int(np.where(ordre == y.argmax())[0][0]) + 1, "prevu": D[s]["noms"].iloc[ordre[0]]}

REGS = (0.003, 0.01, 0.03, 0.1, 0.3)
def hors_edition(D, cols, eds=EDITIONS):
    """Chaque edition predite sans elle ; la regularisation est choisie sans elle non plus."""
    out = {}
    for s in eds:
        S = [k for k in eds if k != s]
        cv = {r: np.mean([note(D, k, cols, apprend(D, [q for q in S if q != k], cols, r))["entropie"] for k in S]) for r in REGS}
        r = min(cv, key=cv.get)
        out[s] = {**note(D, s, cols, apprend(D, S, cols, r)), "reg": r}
    return out

def prevoit(o, s, precedent):
    """Part de votes prevue par la v2 (modeles/m3_v2.json) pour une saison terminee dont calcul/palmares.py est rempli."""
    m = json.loads((MODELES / "m3_v2.json").read_text(encoding="utf-8"))
    X, noms, _, info = tableau(o, s, precedent)
    p = pd.Series(part(X[m["colonnes"]].to_numpy(float), np.array(m["coefficients"])), index=X.index)
    return pd.DataFrame({"joueur": noms, "part": p}).sort_values("part", ascending=False), info
