"""Donnees de la page Analyse : parcours, matchs, competitions et qualites de chaque joueur. Tout est prepare ici ; le navigateur ne fait
que des additions, sur la periode choisie (saison, annee civile ou carriere).

    donnees/joueurs/index.json     noms a chercher, competitions, reperes par poste
    donnees/joueurs/p/xx.json      saisons finies (256 paquets), ecrit par calcul/toutes.py
    donnees/joueurs/c/xx.json      saison en cours (32 paquets), ecrit chaque semaine par calcul/saison.py"""
import json

import numpy as np
import pandas as pd

import niveau
import saison as S

MINIMUM = 900                                                # minutes dans une saison pour entrer dans la recherche
PAQUETS = {"p": 256, "c": 32}
COMPETITIONS = [*S.LIGUES, "Ligue des champions", *S.EUROPE.values(), *S.COUPES.values(), *S.SUPERCOUPES.values(), *S.TOURNOIS.values(), *S.SELECTIONS_SUPP.values()]
# mesures additionnees par competition et par demi-saison ; l'ordre est lu par application/web/analyse.js
MESURES = {"passes_cles": "totalAttAssist", "grosses_occasions": "bigChanceCreated", "dernier_tiers": "finalThirdEntries", "surface": "penAreaEntries", "vers_avant": "accurateFwdZonePass",
           "passes": "totalPass", "passes_reussies": "accuratePass", "touches": "touches", "controles_rates": "unsuccessfulTouch", "pertes": "dispossessed", "tacles": "wonTackle", "interceptions": "interception",
           "recuperations": "ballRecovery", "aeriens_gagnes": "aerialWon", "aeriens_perdus": "aerialLost"}
GROUPE = {"Goalkeeper": "Gardien", "Centre-Forward": "Avant-centre", "Second Striker": "Avant-centre", "Left Winger": "Ailier", "Right Winger": "Ailier", "Left Midfield": "Ailier", "Right Midfield": "Ailier",
          "Attacking Midfield": "Milieu offensif", "Central Midfield": "Milieu", "Defensive Midfield": "Milieu", "Centre-Back": "Défenseur central", "Left-Back": "Latéral", "Right-Back": "Latéral"}
DEFAUT = {"Goalkeeper": "Gardien", "Attack": "Avant-centre", "Midfield": "Milieu", "Defender": "Défenseur central"}
QUANTILES = np.linspace(0, 1, 41)

def paquet(i, n):
    """Meme calcul que dans analyse.js (FNV-1a)."""
    h = 2166136261
    for c in i.encode():
        h = (h ^ c) * 16777619 & 0xFFFFFFFF
    return h % n

def lignes(o):
    """Un joueur de champ, un match : resultat, chiffres du joueur, apport sans poids de match."""
    M = o["matchs"].drop_duplicates("match_id").set_index("match_id")
    j = o["jm"][o["jm"].minutes > 0].copy()
    j = j.merge(o["apports"][["match_id", "player_id", "apport"]].drop_duplicates(["match_id", "player_id"]), on=["match_id", "player_id"], how="left")
    m = M.reindex(j.match_id)
    chez = j.domicile.to_numpy(bool)
    j["adversaire"] = np.where(chez, m.away_team, m.home_team)
    j["bp"], j["bc"] = np.where(chez, m.home_score, m.away_score), np.where(chez, m.away_score, m.home_score)
    j["groupe"] = j.sp.map(GROUPE).fillna(j.poste.map(DEFAUT))
    j["vu"] = j.touches.fillna(0) + j.totalPass.fillna(0) > 0      # actions connues pour ce match
    return j.sort_values("date", kind="stable")

def par90(j):
    """Mesures du profil, une ligne par joueur. Memes formules que dans analyse.js."""
    s = lambda c, z=slice(None): j.loc[z, c].fillna(0).groupby(j.loc[z, "player_id"]).sum()
    mn, tirs, vu = s("minutes") / 90, j.tirs_xg.fillna(False).astype(bool), j.vu
    mt, ma = s("minutes", tirs) / 90, s("minutes", vu) / 90
    A = pd.DataFrame({k: s(c, vu) for k, c in MESURES.items()})
    x = pd.DataFrame({"apport": s("apport") / mn, "buts": (s("buts") - s("penaltys")) / mn, "xg": s("npxg", tirs) / mt, "decisives": s("passes_d") / mn, "xa": s("xa", tirs) / mt})
    for k in ("passes_cles", "grosses_occasions", "dernier_tiers", "surface", "vers_avant", "tacles", "interceptions", "recuperations"):
        x[k] = A[k] / ma
    x["precision"] = 100 * A.passes_reussies / A.passes
    x["conservation"] = 100 - 100 * (A.controles_rates + A.pertes) / A.touches
    x["aeriens"] = 100 * A.aeriens_gagnes / (A.aeriens_gagnes + A.aeriens_perdus)
    return x[s("minutes") >= MINIMUM].replace([np.inf, -np.inf], np.nan)

def reperes(O):
    """Repartition de chaque mesure, poste par poste, sur toutes les saisons finies des cinq grands championnats."""
    X = []
    for o in O.values():
        j = lignes(o)
        x = par90(j)
        cinq = set(j[j.competition.isin(S.CINQ)].player_id)
        X.append(x[x.index.isin(cinq)].assign(groupe=j.groupby(["player_id", "groupe"]).minutes.sum().reset_index().sort_values("minutes").drop_duplicates("player_id", keep="last").set_index("player_id").groupe))
    X = pd.concat(X)
    return {g: {"joueurs": len(q), **{k: [float(f"{v:.4g}") for v in q[k].dropna().quantile(QUANTILES)] for k in X.columns if k != "groupe"}} for g, q in X.groupby("groupe")}

def saison(o, s, V, vote=None, titres=None):
    """Tout ce que la page montre d'une saison : {id: {...}}, et les noms pour la recherche."""
    j, t = lignes(o), o["t"]
    noms, ident = S.noms_usuels(o["jm"])
    N, fiches, index = [], {}, {}
    rangs = {}
    def rang_n(nom):                                         # place d'une equipe dans la liste des noms
        if nom not in rangs:
            rangs[nom] = len(N)
            N.append(nom)
        return rangs[nom]
    cp = {c: k for k, c in enumerate(COMPETITIONS)}
    prog = o["progression"].reindex(t.index).dropna() if o["progression"] is not None else pd.Series(dtype=float)
    rp = prog.rank(ascending=False, method="min").astype(int)
    pp = prog.groupby(t.poste.reindex(prog.index))
    rpp, tpp = pp.rank(ascending=False, method="min").astype(int), pp.transform("size")
    tp = t.groupby("poste").size()
    rv = vote["part"].rank(ascending=False).astype(int) if vote else {}
    officiel = {i: k for k, i in vote["rang_officiel"].items()} if vote else {}
    C = V["courbes"].iloc[:, ::2]
    jours = [int(f"{d:%y%m%d}") for d in C.columns]
    nb = lambda v, k: None if pd.isna(v) else round(float(v), k)
    club = j[j.type == "club"].groupby("player_id").team_name.last()
    for i, g in j.groupby("player_id", sort=False):
        L = [[int(f"{x.date:%y%m%d}"), cp[x.competition], rang_n(x.adversaire), int(x.domicile), nb(x.bp, 0) if pd.isna(x.bp) else int(x.bp), nb(x.bc, 0) if pd.isna(x.bc) else int(x.bc), int(x.minutes), int(x.buts), int(x.penaltys), int(x.passes_d),
              round(100 * x.npxg) if x.tirs_xg and pd.notna(x.npxg) else None, round(100 * x.xa) if x.tirs_xg and x.actions and pd.notna(x.xa) else None, None if pd.isna(x.apport) else round(100 * x.apport), rang_n(x.team_name), int(x.tour)] for x in g.itertuples(index=False)]
        q = g[g.vu]
        A = q.assign(moitie=np.where(q.date.dt.year > s, 1, 0)).groupby(["competition", "moitie"])[["minutes", *MESURES.values()]].sum()
        f = {"m": L, "a": [[cp[c], int(h), *(int(v) for v in x)] for (c, h), x in zip(A.index, A.to_numpy())], "g": g.groupby("groupe").minutes.sum().idxmax() if g.groupe.notna().any() else None}
        if i in t.index:
            x = t.loc[i]
            f["r"] = {"rang": int(x["rang"]), "sur": len(t), "score": nb(x.score, 1), "p1": nb(x.p1, 3), "f": [int(x.r_bas), int(x.r_haut)], "poste": [int(x.rang_poste), int(tp[x.poste])],
                      "volets": [nb(x[k], 2) for k in ("finition", "creation", "construction", "penaltys_v", "impact")]}
            if i in rp.index:
                f["r"]["avance"] = [int(rp[i]), len(prog), int(rpp[i]), int(tpp[i])]
            if vote:
                f["r"]["vote"] = [officiel.get(i), vote["points"].get(i, 0), int(rv[i])] if vote["officiel"] else [None, 0, int(rv[i])]
        if i in C.index:
            y = C.loc[i]
            k = V["classement"].rang.get(i)
            f["n"] = {"c": [[d, round(float(v), 1)] for d, v in zip(jours, y) if pd.notna(v)], "rang": None if k is None else int(k), "sur": len(V["classement"])}
        if titres and ident[i] in titres:
            f["t"] = titres[ident[i]]
        fiches[ident[i]] = f
        index[ident[i]] = [noms[i], None if pd.isna(club.get(i)) else str(club.get(i)), str(g.poste.iloc[-1]), int(g[g.competition.isin(S.LIGUES)].minutes.sum() and g.minutes.sum())]
    return {"noms": N, "fiches": fiches, "index": index}

def _paquets(dossier, genre, saisons):
    """Range les fiches par paquet. Chaque paquet porte ses propres noms d'equipes."""
    n = PAQUETS[genre]
    P = [{"equipes": [], "joueurs": {}} for _ in range(n)]
    vus = [{} for _ in range(n)]
    for s, x in saisons.items():
        for i, f in x["fiches"].items():
            k = paquet(i, n)
            def e(a):
                nom = x["noms"][a]
                if nom not in vus[k]:
                    vus[k][nom] = len(P[k]["equipes"])
                    P[k]["equipes"].append(nom)
                return vus[k][nom]
            P[k]["joueurs"].setdefault(i, {})[str(s)] = {**f, "m": [[*m[:2], e(m[2]), *m[3:13], e(m[13]), m[14]] for m in f["m"]]}
    d = dossier / "joueurs" / genre
    d.mkdir(parents=True, exist_ok=True)
    for v in d.glob("*.json"):
        v.unlink()
    for k, p in enumerate(P):
        (d / f"{k}.json").write_text(json.dumps(p, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")

def _index(dossier, x):
    x["joueurs"].sort(key=lambda j: -j[6])
    (dossier / "joueurs" / "index.json").write_text(json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")

def passe(O, V, votes, titres, dossier):
    """Saisons finies : tous les paquets `p` et l'index."""
    X = {s: saison(o, s, V[s], votes[s], titres[s]) for s, o in O.items()}
    J = {}
    for s in sorted(X):
        for i, (nom, club, poste, mn) in X[s]["index"].items():
            a = J.get(i)
            J[i] = [i, nom, club or (a and a[2]), poste, a[4] if a else s, s, max(mn, a[6] if a else 0)]
    J = {i: a for i, a in J.items() if a[6] >= MINIMUM}
    for x in X.values():
        x["fiches"] = {i: f for i, f in x["fiches"].items() if i in J}
    _paquets(dossier, "p", X)
    _index(dossier, {"competitions": [[c, S.CODE.get(c, "SE")] for c in COMPETITIONS], "mesures": list(MESURES), "reperes": reperes(O), "derniere_finie": max(O), "joueurs": list(J.values())})
    print("Analyse :", len(J), "joueurs,", len(O), "saisons finies.")

def cours(o, s, V, dossier):
    """Saison en cours : paquets `c`, et mise a jour de l'index sans toucher aux saisons finies."""
    f = dossier / "joueurs" / "index.json"
    if not f.exists():
        raise FileNotFoundError("donnees/joueurs/index.json absent : lancer calcul/toutes.py")
    I = json.loads(f.read_text(encoding="utf-8"))
    passes = {j[0]: j for j in I["joueurs"] if j[4] <= I["derniere_finie"]}
    x = saison(o, s, V)
    minimum = MINIMUM * o["avancement"]
    for i, (nom, club, poste, mn) in x["index"].items():
        if i in passes:
            a = passes[i]
            passes[i] = [i, nom, club or a[2], poste, a[4], s, a[6]]
        elif mn >= minimum:
            passes[i] = [i, nom, club, poste, s, s, mn]
    x["fiches"] = {i: q for i, q in x["fiches"].items() if i in passes}
    _paquets(dossier, "c", {s: x})
    I["joueurs"], I["a_jour"] = list(passes.values()), str(o["dernier"])[:10]
    _index(dossier, I)
    print("Analyse :", len(passes), "joueurs,", len(x["fiches"]), "dans la saison en cours.")
