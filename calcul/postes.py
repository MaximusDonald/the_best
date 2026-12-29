"""Merite par poste d'une saison, terminee ou en cours : independant du merite global (docs/plan.md, V3.4-P)."""
import warnings

import numpy as np
import pandas as pd

QUALITES = {"buts": "Buts", "placement": "Placement", "creation": "Création", "dribble": "Dribble", "relance": "Relance", "recuperation": "Récupération", "duels": "Duels"}
_ailier, _lateral = [25, 15, 30, 15, 5, 7, 3], [0, 0, 25, 10, 25, 25, 15]
POIDS = {g: dict(zip(QUALITES, w)) for g, w in {"Avant-centre": [35, 25, 15, 5, 5, 5, 10], "Ailier gauche": _ailier, "Ailier droit": _ailier, "Milieu offensif": [15, 10, 35, 10, 20, 7, 3], "Milieu central": [5, 5, 20, 5, 35, 20, 10],
                                                "Milieu défensif": [0, 0, 10, 5, 35, 30, 20], "Latéral gauche": _lateral, "Latéral droit": _lateral, "Défenseur central": [0, 0, 5, 0, 30, 30, 35]}.items()}
ATTAQUE = {"Avant-centre", "Ailier gauche", "Ailier droit"}
COMPO = {"buts": ["npg"], "placement": ["npxg"], "dribble": ["dribbles"], "recuperation": ["tacles", "interceptions", "recuperations"], "relance": ["passes_avant", "entrees_dernier_tiers", "relances_longues"]}
CONNU = {"npxg": "tirs_xg", "dribbles": "dribbles_connus"}      # mesures absentes de certains matchs : leurs minutes n'y comptent pas

# le onze : dix joueurs de champ par formation, dans l'ordre du terrain
_quatre = ["Latéral gauche", "Défenseur central", "Défenseur central", "Latéral droit"]
_trois, _pistons = ["Défenseur central"] * 3, ["Latéral gauche", "Milieu défensif", "Milieu central", "Latéral droit"]
FORMATIONS = {"4-3-3": [*_quatre, "Milieu central", "Milieu défensif", "Milieu central", "Ailier gauche", "Avant-centre", "Ailier droit"],
              "4-2-3-1": [*_quatre, "Milieu défensif", "Milieu central", "Ailier gauche", "Milieu offensif", "Ailier droit", "Avant-centre"],
              "4-4-2": [*_quatre, "Ailier gauche", "Milieu défensif", "Milieu central", "Ailier droit", "Avant-centre", "Avant-centre"],
              "4-3-1-2": [*_quatre, "Milieu central", "Milieu défensif", "Milieu central", "Milieu offensif", "Avant-centre", "Avant-centre"],
              "3-5-2": [*_trois, *_pistons, "Milieu offensif", "Avant-centre", "Avant-centre"], "3-4-3": [*_trois, *_pistons, "Ailier gauche", "Avant-centre", "Ailier droit"]}
PART_POSTE, MINUTES_POSTE = 0.20, 500                        # de quoi dire qu'un joueur sait jouer a un poste

def onze(valeurs):
    """valeurs : joueur x poste, vide si le joueur n'y joue pas. Meilleure affectation de chaque formation."""
    from scipy.optimize import linear_sum_assignment
    M = {}
    for f, places in FORMATIONS.items():
        v = valeurs[places].to_numpy(float)
        i, j = linear_sum_assignment(np.where(np.isnan(v), -1e6, v), maximize=True)
        o = np.argsort(j)
        M[f] = {"total": float(v[i, j].sum()), "joueurs": [(valeurs.index[a], places[b], float(v[a, b])) for a, b in zip(i[o], j[o])]}
    return M

def numeros(m):
    """Numero de maillot le plus porte dans la saison."""
    n = m[m.shirt_number > 0].groupby(["player_id", "shirt_number"]).size().reset_index(name="n").sort_values("n").drop_duplicates("player_id", keep="last").set_index("player_id").shirt_number
    return n.astype(int)

def gardiens(tirs, jm):
    """Buts evites de chaque gardien : qualite des tirs cadres subis (xGOT) moins les buts encaisses."""
    g = jm[(jm.position == "Goalkeeper") & (jm.minutes >= 80)][["match_id", "player_id", "team_id", "team_name", "competition", "minutes"]].drop_duplicates(["match_id", "team_id"])
    t = tirs[~tirs.csc & tirs.xgot.notna()].groupby(["match_id", "team_id"]).agg(xgot=("xgot", "sum"), buts=("is_goal", "sum")).reset_index().rename(columns={"team_id": "tireur"})
    x = g.merge(t, on="match_id")
    x = x[x.tireur != x.team_id]
    x["xgot"] *= x.groupby("competition").buts.transform("sum") / x.groupby("competition").xgot.transform("sum")
    x["evites"] = x.xgot - x.buts
    x = x.groupby("player_id").agg(club=("team_name", "last"), minutes=("minutes", "sum"), evites=("evites", "sum"), buts=("buts", "sum"))
    return x.assign(numero=numeros(jm).reindex(x.index)).sort_values("evites", ascending=False)

def groupes(m):
    """Poste occupe dans chaque match ; vide pour un remplacant."""
    p, c = m.position, m.position_side.fillna("")
    gauche, cote = c.str.startswith("Left"), c.isin(["Left", "Right"])
    par = [m.match_id, m.team_id]
    trois = ((p == "Defender") & ~cote).groupby(par).transform("sum") >= 3
    pointes = (p == "Striker").groupby(par).transform("sum")
    lateral = ((p == "Defender") & cote) | (p == "Wing Back") | ((p == "Midfielder") & cote & trois)
    ailier = ((p == "Midfielder") & cote & ~trois) | ((p == "Attacking Midfielder") & (c != "Centre")) | ((p == "Striker") & (c != "Centre") & ((pointes >= 3) | cote))
    return np.select([p == "Goalkeeper", lateral & gauche, lateral, p == "Defender", ailier & gauche, ailier, p == "Defensive Midfielder", p == "Midfielder", p == "Attacking Midfielder", p == "Striker"],
                     ["Gardien", "Latéral gauche", "Latéral droit", "Défenseur central", "Ailier gauche", "Ailier droit", "Milieu défensif", "Milieu central", "Milieu offensif", "Avant-centre"], default="")

def classe(jm, actions, ligues, mini, rng):
    """jm : une ligne par joueur-match. Renvoie une ligne par joueur, avec centiles, rang, fourchette et part des tirages gagnes."""
    m = jm.assign(**{k: jm[v] for k, v in actions.items()}, npg=(jm.buts - jm.penaltys).clip(lower=0), decisives=jm.passes_d)
    m["defis"], m["aeriens"], m["groupe"] = m.tacles_tentes + m.dribbles_subis, m.aeriens_gagnes + m.aeriens_perdus, groupes(m)
    stats = [*actions, "defis", "aeriens", "xa", "npg", "npxg", "decisives", "dribbles"]
    for k in stats:                                          # minutes des matchs ou la mesure existe
        m[f"min_{k}"] = m.minutes * m[CONNU[k]].astype(float) if k in CONNU else m.minutes.astype(float)
    groupe = m[m.groupe != ""].groupby(["player_id", "groupe"]).minutes.sum().reset_index().sort_values("minutes").drop_duplicates("player_id", keep="last").set_index("player_id").groupe
    b = m.groupby(["competition", "team_id", "player_id"], as_index=False).agg(club=("team_name", "last"), minutes=("minutes", "sum"), **{k: (k, "sum") for k in stats}, **{f"min_{k}": (f"min_{k}", "sum") for k in stats})
    cl, eq = b.groupby("competition"), b.groupby(["competition", "team_id"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
        for k in stats:
            t = f"min_{k}"
            b[f"n_{k}"] = b[k]
            b[f"lig_{k}"] = (cl[k].transform("sum") / cl[t].transform("sum").clip(lower=1)) * b[t]
            b[f"att_{k}"] = (eq[k].transform("sum") / eq[t].transform("sum").clip(lower=1)) * b[t]
    base = b[b.competition.isin(ligues)].sort_values("minutes").groupby("player_id").agg(club=("club", "last"), championnat=("competition", "last"))
    base = base.join(b.groupby("player_id")[["minutes", *[k for k in b if k.startswith(("n_", "lig_", "att_"))]]].sum())
    base["groupe"], base["numero"] = groupe.reindex(base.index), numeros(m).reindex(base.index)
    u = m[~m.groupe.isin(["", "Gardien"])].pivot_table(index="player_id", columns="groupe", values="minutes", aggfunc="sum").reindex(columns=[*POIDS]).fillna(0)
    sait = ((u >= MINUTES_POSTE * mini / 1800) & u.ge(PART_POSTE * u.sum(axis=1), axis=0)).reindex(base.index).fillna(False)
    valeurs = pd.DataFrame(np.nan, index=base.index, columns=[*POIDS])
    def z(v, ref):
        mu, sd = v[ref].mean(), v[ref].std()
        return ((v - mu) / sd).clip(-3, 3) if sd > 0 else v * np.nan
    def qualites(d, ref, gr):
        q = pd.DataFrame(index=d.index)
        action = lambda k: sum(z(np.sqrt(d[f"n_{k}"] / d[f"{r}_{k}"].where((d.minutes >= min(450, mini)) & (d[f"{r}_{k}"] > 0))), ref) for r in ("lig", "att")) / 2
        def taux(reussis, total, k):
            r = d.loc[ref, reussis].sum() / max(total[ref].sum(), 1)
            return z(((d[reussis] + k * r) / (total + k)).where(total > 0), ref)
        for n, L in {**COMPO, "creation": ["passes_cles", "xa", "decisives" if gr in ATTAQUE else "entrees_surface"]}.items():
            q[n] = pd.concat([action(k) for k in L], axis=1).mean(axis=1)
        pertes = z(-(d.n_controles_rates + d.n_ballons_perdus) / d.n_touches.where(d.n_touches > 0), ref)
        surete = pd.concat([taux("n_passes_reussies", d.n_passes, 200), pertes], axis=1).mean(axis=1)
        q["relance"] = pd.concat([q.relance * 0.75, surete.fillna(0) * 0.25], axis=1).sum(axis=1).where(q.relance.notna())
        aerien = taux("n_aeriens_gagnes", d.n_aeriens, 30)
        q["duels"] = aerien if gr == "Avant-centre" else pd.concat([taux("n_tacles_tentes", d.n_defis, 20), aerien], axis=1).mean(axis=1)
        return q[[*QUALITES]].apply(lambda v: z(v, ref))
    tout = []
    for gr, poids in POIDS.items():
        d = base[(base.groupe == gr) | sait[gr]].copy()
        ref = (d.minutes >= mini) & (d.groupe == gr)
        q = qualites(d, ref, gr)
        note = (q[[*QUALITES]].fillna(0) @ pd.Series(poids) / 100 * d.minutes / 3000).where((d.minutes >= mini) & sait[gr].reindex(d.index))
        valeurs.loc[d.index, gr] = note / note[ref].std()
        q, ref, d = q[d.groupe == gr], ref[d.groupe == gr], d[d.groupe == gr]
        d = d[["club", "championnat", "groupe", "minutes", "numero"]]
        for k in QUALITES:
            v = np.sort(q.loc[ref, k].dropna().to_numpy())
            d["c_" + k] = (np.searchsorted(v, q[k].to_numpy(), side="right") / max(len(v), 1) * 100)
            d.loc[q[k].isna(), "c_" + k] = np.nan
        utiles = [k for k in QUALITES if poids[k]]
        c = (ref & q[utiles].notna().all(axis=1)).to_numpy()
        d["effectif"], d["rang"], d["bas"], d["haut"], d["premier"], d["score"] = int(c.sum()), np.nan, np.nan, np.nan, np.nan, np.nan
        if c.any():
            Q, w, jeu = q.loc[c, utiles].to_numpy(), np.array([poids[k] / 100 for k in utiles]), (d.minutes[c] / 3000).to_numpy()      # ce qui depasse la moyenne du poste, fois le temps de jeu
            d.loc[c, "score"] = (Q @ w) * jeu
            d.loc[c, "rang"] = pd.Series(-(Q @ w) * jeu).rank(method="first").to_numpy()
            W = w * rng.uniform(0.5, 1.5, (1000, len(w)))
            T = (-(Q @ (W / W.sum(1, keepdims=True)).T) * jeu[:, None]).argsort(0).argsort(0) + 1
            d.loc[c, "bas"], d.loc[c, "haut"], d.loc[c, "premier"] = np.percentile(T, 10, axis=1), np.percentile(T, 90, axis=1), (T == 1).mean(1)
        tout.append(d)
    return pd.concat(tout), onze(valeurs)

def volet_application(r, xi, buts_evites, noms, ident, avancement):
    """La partie `saisons[s]` de postes.json. noms : nom affiche ; ident : identifiant des joueurs presents dans la page."""
    ent = lambda v: None if pd.isna(v) else int(round(v))
    notes = lambda x: [ent(x["c_" + k]) for k in QUALITES]
    postes = {g: {"effectif": int(r[r.groupe == g].rang.notna().sum()), "joueurs": [{"id": ident.get(i), "nom": noms[i], "club": x.club, "minutes": ent(x.minutes), "rang": ent(x["rang"]), "bas": ent(x.bas), "haut": ent(x.haut),
              "premier": round(float(x.premier), 3), "qualites": notes(x)} for i, x in r[(r.groupe == g) & (r["rang"] <= 25)].sort_values("rang").iterrows()]} for g in POIDS}
    profils = {ident[i]: {"poste": x.groupe, "rang": ent(x["rang"]), "effectif": int(x.effectif), "qualites": notes(x)} for i, x in r[r.index.isin(ident)].iterrows() if pd.notna(x.c_recuperation)}
    club, gr, no = r.club.to_dict(), r.groupe.to_dict(), r.numero.to_dict()
    G = [{"id": None, "nom": noms[i], "club": x.club, "numero": ent(x.numero), "poste": "Gardien", "evites": round(float(x.evites), 1), "buts": int(x.buts)} for i, x in buts_evites.head(3).iterrows()]
    formations = {f: {"total": round(x["total"], 1), "joueurs": [{"id": ident.get(i), "nom": noms[i], "club": club[i], "numero": ent(no[i]), "poste": p, "habituel": gr[i], "valeur": round(v, 2)} for i, p, v in x["joueurs"]]} for f, x in xi.items()}
    onze_ = {"retenue": max(formations, key=lambda f: xi[f]["total"]), "gardiens": G, "formations": formations}
    return {"onze": onze_, "etat": "complete" if avancement == 1 else "en_cours", "part": round(avancement, 3), "postes": postes, "profils": profils}
