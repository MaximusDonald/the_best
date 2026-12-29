"""Niveau d'un joueur : son apport par match au-dessus de l'attendu, avec un oubli progressif du passe.

Il se met a jour apres chaque match et se lit la veille d'une competition. Il ne compte pas dans le merite, qui juge seulement la saison.
Reglages choisis sur 2017/18-2022/23, controles sur 2023/24-2025/26 (docs/plan.md, V3.3)."""
import json

import numpy as np
import pandas as pd

from saison import LIGUES, MODELES, TOURNOIS

OUBLI, PRUDENCE = 540.0, 900.0          # jours ; minutes d'un joueur moyen ajoutees a chacun
UNITE = 900.0                            # 10 matchs
FICHIER, DEPART = MODELES / "niveau.json", MODELES / "niveau_depart.json"
PHASES = [("Ligue des champions", False, "Ligue des champions, début"), ("Ligue des champions", True, "Ligue des champions, élimination directe")]
NOM_TOURNOI = {"FIFA World Cup": "Coupe du monde", "UEFA Euro": "Euro", "Copa America": "Copa América", "African Cup of Nations": "Coupe d'Afrique des nations"}

def vide():
    return pd.DataFrame({"A": [], "M": []}, dtype=float), pd.Timestamp("2011-07-01")

def lit(etat, d, jour):
    """Sommes avec oubli la veille de `jour` : etat de depart, puis matchs deja joues."""
    E, depuis = etat
    q = d[d.date < jour]
    w = np.exp(-(jour - q.date).dt.days / OUBLI)
    x = pd.DataFrame({"A": q.apport * w, "M": q.minutes * w}).groupby(q.player_id).sum()
    return (E * np.exp(-(jour - depuis).days / OUBLI)).add(x, fill_value=0.0)

def avance(etat, d, s):
    jour = max(pd.Timestamp(s + 1, 8, 1), d.date.max() + pd.Timedelta(days=1))
    x = lit(etat, d, jour)
    return x[x.M >= 45], jour

def regle(D):
    """Joueur moyen et variabilite d'un match, mesures sur 2017/18-2022/23."""
    d = pd.concat([D[s] for s in range(2017, 2023)])
    m = d.apport.sum() / d.minutes.sum()
    g = d.groupby("player_id")
    e = d.apport - g.apport.transform("sum") / g.minutes.transform("sum") * d.minutes
    q = g.minutes.transform("sum") >= 3000
    bruit = {p: float(np.sqrt((e[q & (d.poste == p)] ** 2).sum() / max(d.minutes[q & (d.poste == p)].sum(), 1.0) * 90)) for p in ("Attack", "Midfield", "Defender", "Goalkeeper")}
    r = {"moyenne_par_minute": float(m), "bruit_par_match": bruit}
    FICHIER.write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r

def valeur(x, r):
    return UNITE * ((x.A + PRUDENCE * r["moyenne_par_minute"]) / (x.M + PRUDENCE) - r["moyenne_par_minute"])

def volet(etat, d, s, avancement, r):
    """Classement en fin de saison (ou a ce jour), courbe et rendez-vous de chaque joueur."""
    debut, fin = pd.Timestamp(s, 8, 1), d.date.max() + pd.Timedelta(days=1)
    poste = d.groupby("player_id").poste.last()
    ligue = d[d.competition.isin(LIGUES)]
    actifs = ligue.groupby("player_id").minutes.sum()
    actifs = set(actifs[actifs >= 900 * avancement].index)
    def photo(jour):
        x = lit(etat, d, jour)
        v = valeur(x, r)
        ok = v[(x.M >= 1800) & v.index.isin(actifs)]
        return v, ok.rank(ascending=False, method="first")
    v1, r1 = photo(fin)
    v0, _ = photo(debut)
    classement = pd.DataFrame({"niveau": v1, "rang": r1, "debut": v0.reindex(v1.index)}).dropna(subset=["rang"]).sort_values("rang")
    jours = [*pd.date_range(debut, fin - pd.Timedelta(days=5), freq="14D"), fin]
    courbes = pd.DataFrame({j: valeur(lit(etat, d, j), r) for j in jours})
    rdv = {}
    def ajoute(q, titre, code):
        if q.empty:
            return
        jour = q.date.min()
        v, rg = photo(jour)
        g = q.groupby("player_id")[["apport", "minutes", "avance"]].sum()
        g["n"] = q.groupby("player_id").size()
        g["poste"] = poste.reindex(g.index)
        fait = UNITE * (g.apport / g.minutes - r["moyenne_par_minute"])
        base = v.reindex(g.index).fillna(0.0)
        z = (fait - base) / (UNITE / 90 * g.poste.map(r["bruit_par_match"]).fillna(r["bruit_par_match"]["Midfield"]) / np.sqrt(g.minutes / 90))
        gm = g[(g.poste == "Midfield") & (g.minutes >= 270)]
        av = (gm.avance / gm.minutes).rank(ascending=False, method="min")
        for i, x in g.iterrows():
            if x.minutes >= 90:
                rdv.setdefault(i, []).append({"titre": titre, "code": code, "date": str(jour)[:10], "niveau": round(float(base[i]), 1), "rang": int(rg[i]) if i in rg.index else None, "sur": len(rg),
                                              "matchs": int(x.n), "minutes": int(x.minutes), "fait": round(float(fait[i]), 1), "avis": "haut" if z[i] >= 1 else "bas" if z[i] <= -1 else "egal",
                                              "avance": [int(av[i]), len(av)] if i in av.index and code != "CH" else None})
    for cp in LIGUES:
        ajoute(d[d.competition == cp], cp, "CH")
    for cp, ko, titre in PHASES:
        q = d[d.competition == cp]
        ajoute(q[(q.tour >= 1) == ko], titre, "C1")
    for cp in (*TOURNOIS.values(), "UEFA Nations League", "Coupe du monde des clubs"):
        ajoute(d[d.competition == cp], NOM_TOURNOI.get(cp, cp), "SE" if cp != "Coupe du monde des clubs" else "SU")
    for L in rdv.values():
        L.sort(key=lambda x: x["date"])
    return {"classement": classement, "courbes": courbes, "rdv": rdv, "poste": poste}

def export(V, choix, noms, ident, clubs):
    """Partie `niveau` du fichier de la saison, et complement des fiches."""
    c = V["classement"].head(30)
    n = lambda v: None if pd.isna(v) else round(float(v), 1)
    liste = [{"id": ident.get(i), "nom": noms[i], "poste": V["poste"][i], "club": clubs.get(i), "rang": int(x["rang"]), "niveau": n(x.niveau), "debut": n(x.debut)} for i, x in c.iterrows()]
    fiches = {}
    for i in choix:
        if i in V["courbes"].index:
            y = V["courbes"].loc[i].dropna()
            k = V["classement"]["rang"].get(i)
            fiches[i] = {"rang": None if k is None else int(k), "sur": len(V["classement"]), "courbe": [[str(j)[:10], round(float(a), 2)] for j, a in y.items()], "rendez_vous": V["rdv"].get(i, [])}
    return liste, fiches

def ecrit_depart(etat, s):
    E, jour = etat
    DEPART.write_text(json.dumps({"saison": s, "date": str(jour)[:10], "etat": {i: [round(float(a), 3), round(float(m))] for i, a, m in zip(E.index, E.A, E.M)}}, separators=(",", ":")), encoding="utf-8")

def lit_depart(s):
    x = json.loads(DEPART.read_text(encoding="utf-8"))
    if x["saison"] != s:
        raise ValueError(f"niveau_depart.json concerne {x['saison']}, pas {s} : lancer calcul/toutes.py")
    return pd.DataFrame.from_dict(x["etat"], orient="index", columns=["A", "M"]).astype(float), pd.Timestamp(x["date"])
