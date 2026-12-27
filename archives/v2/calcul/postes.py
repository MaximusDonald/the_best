"""Classement par poste d'une saison, terminee ou en cours : memes qualites, memes poids que le notebook 06."""
import warnings

import numpy as np
import pandas as pd

POIDS = {"Milieu": {"recuperation": 0.30, "duels": 0.15, "relance": 0.35, "creation": 0.20}, "Milieu offensif": {"recuperation": 0.15, "duels": 0.10, "relance": 0.30, "creation": 0.45},
         "Défenseur central": {"recuperation": 0.30, "duels": 0.35, "relance": 0.30, "creation": 0.05}, "Latéral": {"recuperation": 0.30, "duels": 0.20, "relance": 0.25, "creation": 0.25}}
QUALITES = ["recuperation", "duels", "relance", "creation"]
COMPO = {"recuperation": ["tacles", "interceptions", "recuperations"], "relance": ["passes_avant", "entrees_dernier_tiers", "relances_longues"], "creation": ["passes_cles", "xa", "entrees_surface"]}

def classe(jm, actions, ligues, mini, rng):
    """jm : une ligne par joueur-match, colonnes Opta. Renvoie une ligne par joueur, avec centiles, rang et fourchette de rang."""
    m = jm.assign(**{k: jm[v] for k, v in actions.items()})
    m["defis"], m["aeriens"] = m.tacles_tentes + m.dribbles_subis, m.aeriens_gagnes + m.aeriens_perdus
    stats = [*actions, "defis", "aeriens", "xa"]
    cote, p, trois = m.position_side.isin(["Left", "Right"]), m.position, m.team_formation.astype(str).str[0].isin(["3", "5"])
    m["groupe"] = np.select([p == "Goalkeeper", (p == "Defender") & ~cote, (p == "Defender") | (p == "Wing Back") | ((p == "Midfielder") & cote & trois), (p == "Defensive Midfielder") | ((p == "Midfielder") & ~cote),
                             (p == "Attacking Midfielder") & ~cote, p.isin(["Midfielder", "Attacking Midfielder", "Striker"])], ["Gardien", "Défenseur central", "Latéral", "Milieu", "Milieu offensif", "Attaquant"], default="")
    groupe = m[m.groupe != ""].groupby(["player_id", "groupe"]).minutes.sum().reset_index().sort_values("minutes").drop_duplicates("player_id", keep="last").set_index("player_id").groupe
    b = m.groupby(["competition", "team_id", "player_id"], as_index=False).agg(club=("team_name", "last"), minutes=("minutes", "sum"), **{k: (k, "sum") for k in stats})
    cl, eq = b.groupby("competition"), b.groupby(["competition", "team_id"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
        for k in stats:
            b[f"n_{k}"] = b[k]
            b[f"lig_{k}"] = cl[k].transform("sum") / cl.minutes.transform("sum") * b.minutes
            b[f"att_{k}"] = eq[k].transform("sum") / eq.minutes.transform("sum") * b.minutes
    base = b[b.competition.isin(ligues)].sort_values("minutes").groupby("player_id").agg(club=("club", "last"), championnat=("competition", "last"))
    base = base.join(b.groupby("player_id")[["minutes", *[k for k in b if k.startswith(("n_", "lig_", "att_"))]]].sum())
    base["groupe"] = groupe.reindex(base.index)
    def z(v, ref):
        mu, sd = v[ref].mean(), v[ref].std()
        return ((v - mu) / sd).clip(-3, 3) if sd > 0 else v * np.nan
    def qualites(d, ref):
        q = pd.DataFrame(index=d.index)
        action = lambda k: sum(z(np.sqrt(d[f"n_{k}"] / d[f"{r}_{k}"].where((d.minutes >= min(450, mini)) & (d[f"{r}_{k}"] > 0))), ref) for r in ("lig", "att")) / 2
        def taux(reussis, total, k):
            r = d.loc[ref, reussis].sum() / max(total[ref].sum(), 1)
            return z(((d[reussis] + k * r) / (total + k)).where(total > 0), ref)
        for n, L in COMPO.items():
            q[n] = pd.concat([action(k) for k in L], axis=1).mean(axis=1)
        pertes = z(-(d.n_controles_rates + d.n_ballons_perdus) / d.n_touches.where(d.n_touches > 0), ref)
        surete = pd.concat([taux("n_passes_reussies", d.n_passes, 200), pertes], axis=1).mean(axis=1)
        q["relance"] = pd.concat([q.relance * 0.75, surete.fillna(0) * 0.25], axis=1).sum(axis=1).where(q.relance.notna())
        q["duels"] = pd.concat([taux("n_tacles_tentes", d.n_defis, 20), taux("n_aeriens_gagnes", d.n_aeriens, 30)], axis=1).mean(axis=1)
        return q[QUALITES].apply(lambda v: z(v, ref))
    tout = []
    for gr in [*POIDS, "Attaquant"]:
        d = base[base.groupe == gr].copy()
        ref = d.minutes >= mini
        q = qualites(d, ref)
        d = d[["club", "championnat", "groupe", "minutes"]]
        for k in QUALITES:
            v = np.sort(q.loc[ref, k].dropna().to_numpy())
            d["c_" + k] = (np.searchsorted(v, q[k].to_numpy(), side="right") / max(len(v), 1) * 100)
            d.loc[q[k].isna(), "c_" + k] = np.nan
        c = (ref & q.notna().all(axis=1)).to_numpy()
        d["effectif"], d["rang"], d["bas"], d["haut"] = int(c.sum()), np.nan, np.nan, np.nan
        if gr in POIDS and c.any():
            Q, w, jeu = q[c].to_numpy(), np.array([POIDS[gr][k] for k in QUALITES]), (d.minutes[c] / (d.minutes[c] + 900)).to_numpy()
            d.loc[c, "rang"] = pd.Series(-(Q @ w) * jeu).rank(method="first").to_numpy()
            W = w * rng.uniform(0.5, 1.5, (1000, 4))
            T = (-(Q @ (W / W.sum(1, keepdims=True)).T) * jeu[:, None]).argsort(0).argsort(0) + 1
            d.loc[c, "bas"], d.loc[c, "haut"] = np.percentile(T, 10, axis=1), np.percentile(T, 90, axis=1)
        tout.append(d)
    return pd.concat(tout)

def volet_application(r, noms, ident, avancement):
    """La partie `saisons[s]` de postes.json. noms : nom affiche ; ident : identifiant des joueurs presents dans la page."""
    ent = lambda v: None if pd.isna(v) else int(round(v))
    quatre = lambda x: [ent(x["c_" + k]) for k in QUALITES]
    postes = {g: {"effectif": int(r[r.groupe == g].rang.notna().sum()), "joueurs": [{"id": ident.get(i), "nom": noms[i], "club": x.club, "championnat": x.championnat, "minutes": ent(x.minutes), "rang": ent(x["rang"]), "bas": ent(x.bas),
              "haut": ent(x.haut), "qualites": quatre(x)} for i, x in r[(r.groupe == g) & (r["rang"] <= 25)].sort_values("rang").iterrows()]} for g in POIDS}
    profils = {ident[i]: {"poste": x.groupe, "rang": ent(x["rang"]), "effectif": int(x.effectif), "qualites": quatre(x)} for i, x in r[r.index.isin(ident)].iterrows() if pd.notna(x.c_recuperation)}
    return {"etat": "complete" if avancement == 1 else "en_cours", "part": round(avancement, 3), "source": "pannadata (Opta)", "postes": postes, "profils": profils}
