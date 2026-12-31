"""Complete les feuilles de match incompletes de la source, de la meme facon pour toutes les saisons (docs/plan.md, V3.3-H).

Calendrier, minutes, titulaires, totaux, postes d'avant 2014 et xA : rien n'est invente, tout est recompte dans d'autres tables de la meme source.
    python calcul/complements.py apprend --brut brut      relit la traduction des cases en postes et l'echelle de la xA"""
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import saison as S

REGLAGES = S.MODELES / "complements.json"                    # cases -> postes (2014-2018), echelle de la xA (2015/16)
ETIQUETTES_2014 = 2014                                       # avant, Opta nommait « attaquant » l'ailier d'un 4-2-3-1
CORRECTIONS = S.MODELES / "corrections_opta.json"            # identifiants et doubles changements fautifs de la source, 2011-2019
PASSES = S.RACINE / "donnees" / "passes_completees.csv"       # passes decisives de Transfermarkt, la ou Opta n'en donne presque pas (2012/13 a 2018/19)
FA_CUP = S.RACINE / "donnees" / "fa_cup_2012_2015.csv"         # joueurs de Premier League en FA Cup : Opta n'a aucune feuille avant 2016/17
PASSES_MATCH, JOUEURS_MATCH = 200, 22
TOTAUX = ["totalPass", "accuratePass", "accurateFwdZonePass", "accurateBackZonePass", "finalThirdEntries", "penAreaEntries", "totalAttAssist", "bigChanceCreated", "wonTackle", "totalTackle", "interception",
          "ballRecovery", "challengeLost", "aerialWon", "aerialLost", "longPassOwnToOppSuccess", "touches", "unsuccessfulTouch", "dispossessed", "penaltyWon"]
TIRS, TOUCHES = [13, 14, 15, 16], [1, 2, 3, 7, 8, 10, 11, 12, 13, 14, 15, 16, 41, 42, 50, 52, 54, 61]
UTILES = sorted({*TOUCHES, 4, 44, 45, 49})

def stats(brut):
    return S.telecharge(brut, "opta_player_stats.parquet", S.OPTA)

def calendrier(brut, fx):
    """Ajoute les matchs de 2010/11 a 2012/13 absents du calendrier, lus dans les feuilles de match."""
    t = pq.read_table(stats(brut), columns=["match_id", "match_date", "team_id", "team_name", "team_position", "home_score", "away_score", "competition", "season"],
                      filters=[("season", "in", ["2010-2011", "2011-2012", "2012-2013"]), ("competition", "in", [*S.NOMS, *S.AJOUTS])]).to_pandas()
    t = t[~t.match_id.isin(set(fx.match_id))]
    q = {c: t[t.team_position == c].drop_duplicates("match_id").set_index("match_id") for c in ("home", "away")}
    x = q["home"][["match_date", "home_score", "away_score", "competition", "season"]].join(q["home"][["team_id", "team_name"]].set_axis(["home_team_id", "home_team"], axis=1)).join(
        q["away"][["team_id", "team_name"]].set_axis(["away_team_id", "away_team"], axis=1), how="inner")
    connus = pd.concat([fx[["home_team_id", "home_team"]].set_axis(["i", "n"], axis=1), fx[["away_team_id", "away_team"]].set_axis(["i", "n"], axis=1)]).value_counts().reset_index().drop_duplicates("i").set_index("i").n      # le nom le plus frequent
    for c in ("home", "away"):                               # « Barcelona » en 2012, « FC Barcelona » ensuite : un seul nom
        x[f"{c}_team"] = x[f"{c}_team_id"].map(connus).fillna(x[f"{c}_team"])
    c = pd.read_csv(FA_CUP).drop_duplicates("match_id").rename(columns={"date": "match_date"})      # la FA Cup de 2012/13
    c = c[~c.match_id.isin(set(fx.match_id))].assign(competition="FA_Cup", match_status="Played", season=lambda d: d.saison.astype(str) + "-" + (d.saison + 1).astype(str))
    return pd.concat([fx, *(y.assign(match_status="Played")[list(fx.columns)] for y in (x.reset_index(), c))], ignore_index=True)

_corrige = {}
def corrections():
    if not _corrige:
        x = json.loads(CORRECTIONS.read_text(encoding="utf-8"))
        _corrige.update(ids={(m, e, i): v for m, e, i, v in x["identifiants"]}, changements=x["changements"])
    return _corrige

def identifiants(d, colonnes=("player_id",)):
    """Remet le joueur de la feuille de match quand les evenements l'ont sous un autre identifiant, ou sans identifiant."""
    ids = corrections()["ids"]
    touches = d.match_id.isin({k[0] for k in ids})
    for c in colonnes:
        d.loc[touches, c] = [ids.get((m, e, i or ""), i) for m, e, i in zip(d.match_id[touches], d.team_id[touches], d.loc[touches, c].fillna(""))]
    return d

def changements(brut, ids):
    """Remplacements et exclusions. Un double changement mal lu par la source (deux fois le meme sortant) est relu dans les evenements."""
    import historique_2008
    ev = pq.read_table(S.telecharge(brut, "opta_events.parquet", S.OPTA), columns=["match_id", "event_type", "minute", "team_id", "player_id", "player_on_id", "player_off_id"],
                       filters=[("match_id", "in", list(ids)), ("event_type", "in", ["substitution", "red_card", "second_yellow"])]).to_pandas()
    eh = historique_2008.changements(brut, ids)
    if not eh.empty:
        ev = pd.concat([ev, eh], ignore_index=True)
    bons = {m: v for m, v in corrections()["changements"].items() if m in set(ev.match_id)}
    ev = ev[~(ev.match_id.isin(bons) & ev.event_type.eq("substitution"))]
    x = pd.DataFrame([(m, "substitution", float(mi), e, "", on, off) for m, v in bons.items() for mi, e, on, off in v], columns=ev.columns)
    return identifiants(pd.concat([ev, x], ignore_index=True) if len(x) else ev.reset_index(drop=True), ("player_id", "player_on_id", "player_off_id"))

def feuilles(brut, ids, colonnes):
    """Une ligne par joueur ayant joue ; minutes et titulaires reconstruits dans les matchs ou ils manquent."""
    col_req = list(dict.fromkeys([*colonnes, "match_id", "team_id", "player_id", "position", "minsPlayed", "gameStarted"]))
    col = list(dict.fromkeys([*col_req, "goals", "goalAssist"]))
    st = pq.read_table(stats(brut), columns=col, filters=[("match_id", "in", list(ids))]).to_pandas().drop_duplicates(["match_id", "player_id"]).reset_index(drop=True)
    st["minsPlayed"] = st.minsPlayed.fillna(0)
    st["minutes_estimees"] = False
    g = st.assign(a=st.minsPlayed > 0, b=st.position != "Substitute").groupby("match_id")[["a", "b"]].sum()
    trous = set(g.index[(g.a < JOUEURS_MATCH) & (g.b >= 20)])
    if trous:
        tous = pq.read_table(S.telecharge(brut, "opta_events.parquet", S.OPTA), columns=["match_id", "minute"], filters=[("match_id", "in", list(trous))]).to_pandas()
        ev = changements(brut, trous)
        fin = np.where(tous.groupby("match_id").minute.max().reindex(sorted(trous)).fillna(0) > 105, 120, 90)      # au-dela de 105 : prolongation
        fin = pd.Series(fin, index=sorted(trous))
        su, ro = ev[ev.event_type == "substitution"], ev[ev.event_type.isin(["red_card", "second_yellow"])]
        premier = lambda x, c: x.groupby(["match_id", c]).minute.min()
        q = st.match_id.isin(trous)
        k = [pd.MultiIndex.from_frame(st.loc[q, ["match_id", "player_id"]])]
        entre, sort, rouge = (premier(x, c).reindex(k[0]).to_numpy(float) for x, c in ((su, "player_on_id"), (su, "player_off_id"), (ro, "player_id")))
        tit, f = (st.position[q] != "Substitute").to_numpy(), st.match_id[q].map(fin).to_numpy(float)
        bout = np.fmin(np.fmin(sort, rouge), f)
        st.loc[q, "gameStarted"] = tit.astype(float)
        st.loc[q, "minsPlayed"] = np.where(tit, np.maximum(bout, 1), np.where(np.isnan(entre), 0, np.maximum(bout - np.nan_to_num(entre), 1)))
        st.loc[q, "minutes_estimees"] = ~tit & ~np.isnan(entre)
    sans_entree = (st.minsPlayed == 0) & ((st.goals.fillna(0) > 0) | (st.goalAssist.fillna(0) > 0))
    if sans_entree.any():
        st.loc[sans_entree, "minsPlayed"] = 20.0
        st.loc[sans_entree, "minutes_estimees"] = True
    st = st[[*col_req, "minutes_estimees"]]
    import historique_2008
    eh = historique_2008.feuilles(brut, ids, colonnes)
    if not eh.empty:
        eh["minutes_estimees"] = False
        st = pd.concat([st, eh], ignore_index=True)
    return st[st.minsPlayed > 0].reset_index(drop=True)

def evenements(brut, comp, saison, ids, types):
    t = pq.read_table(S.telecharge(brut, f"events_{comp}.parquet", S.OPTA), columns=["match_id", "event_id", "type_id", "player_id", "team_id", "period_id", "minute", "second", "x", "y", "end_x", "end_y", "outcome", "qualifier_json"],
                      filters=[("season", "==", saison), ("type_id", "in", types), ("match_id", "in", list(ids))]).to_pandas()
    return identifiants(t.sort_values(["match_id", "period_id", "minute", "second"], kind="stable").reset_index(drop=True))

def recompte(brut, comp, saison, ids):
    """Totaux et xA brute (xG des tirs amenes) de chaque joueur, depuis les evenements."""
    e = evenements(brut, comp, saison, ids, UTILES)
    e = e[e.period_id.isin([1, 2, 3, 4])].reset_index(drop=True)
    if e.empty:
        return pd.DataFrame(columns=[*TOTAUX, "xa_brute"], index=pd.MultiIndex.from_tuples([], names=["match_id", "player_id"]))
    q = e.qualifier_json.fillna("")
    a = lambda n: q.str.contains(f'"{n}":', regex=False)
    T, ok, passe = e.type_id, e.outcome == 1, e.type_id == 1
    courante, main = passe & ~a(107) & ~a(123), a(2)
    surface = lambda x, y: (x >= 83) & y.between(21.1, 78.9)
    M = {"totalPass": courante & ~main, "accuratePass": courante & ~main & ok, "accurateFwdZonePass": courante & ok & (e.end_x > 50), "accurateBackZonePass": courante & ok & (e.end_x <= 50),
         "finalThirdEntries": passe & (e.x < 66.6) & (e.end_x >= 66.6), "penAreaEntries": passe & ~surface(e.x, e.y) & surface(e.end_x, e.end_y), "totalAttAssist": passe & a(210),
         "wonTackle": (T == 7) & ok, "totalTackle": T == 7, "interception": T == 8, "ballRecovery": T == 49, "challengeLost": T == 45, "aerialWon": (T == 44) & ok, "aerialLost": (T == 44) & ~ok,
         "longPassOwnToOppSuccess": passe & ok & (e.x < 50) & (e.end_x > 50), "touches": T.isin(TOUCHES), "unsuccessfulTouch": (T == 61) & ~ok, "dispossessed": T == 50, "penaltyWon": (T == 4) & ok & a(9)}
    out = pd.DataFrame({k: v.astype(float) for k, v in M.items()}).groupby([e.match_id, e.player_id]).sum()
    # un tir « assiste » (29) revient a la derniere passe cle (210) de la meme equipe
    cle, tir = T.isin([1, 2]) & a(210), T.isin(TIRS) & a(29)
    z = e[cle | tir].assign(cle=cle, grosse=a(214))
    z["passeur"] = z.player_id.where(z.cle)
    z["passeur"] = z.groupby(["match_id", "team_id"]).passeur.shift(1)
    z = z[~z.cle & z.passeur.notna()]
    xg = pq.read_table(S.telecharge(brut, "opta_shot_events.parquet", S.OPTA), columns=["match_id", "event_id", "xg"], filters=[("match_id", "in", list(ids))]).to_pandas().drop_duplicates(["match_id", "event_id"])
    z = z.merge(xg, on=["match_id", "event_id"], how="left").groupby(["match_id", "passeur"]).agg(bigChanceCreated=("grosse", "sum"), xa_brute=("xg", "sum")).rename_axis(["match_id", "player_id"])
    return out.join(z, how="outer").fillna(0.0)[[*TOTAUX, "xa_brute"]]

def totaux(brut, jm, sans_xa):
    """Remplit les totaux absents et donne la xA des competitions (code, saison) de `sans_xa`. jm : une ligne par joueur et match."""
    passes = jm.groupby("match_id").totalPass.sum()
    trous = set(passes.index[passes < PASSES_MATCH])
    xa = pd.Series(np.nan, index=jm.index)
    cle = pd.MultiIndex.from_frame(jm[["match_id", "player_id"]])
    for (cp, sa), x in jm.groupby(["code", "season"]):
        if cp in S.SELECTIONS_SUPP:
            continue
        ids = set(x.match_id) if (cp, sa) in sans_xa else set(x.match_id) & trous
        if not ids:
            continue
        r = recompte(brut, cp, sa, ids)
        if r.empty:
            continue
        n = r.totalPass.groupby(level=0).sum()
        connus = set(n.index[n >= PASSES_MATCH])
        q = jm.match_id.isin(connus) & jm.match_id.isin(ids)
        v = r.reindex(cle[q]).fillna(0.0)
        if (cp, sa) in sans_xa:
            xa[q] = v.xa_brute.to_numpy()
        w = jm.match_id.isin(trous & connus)
        jm.loc[w, TOTAUX] = r.reindex(cle[w]).fillna(0.0)[TOTAUX].to_numpy()
    connu = jm.groupby("match_id").totalPass.transform("sum") >= PASSES_MATCH
    return jm, xa * json.loads(REGLAGES.read_text(encoding="utf-8"))["echelle_xa"], connu

def compositions(brut, comp, saison, ids, maillots={}):
    """Formation et case (1 a 11) de chaque titulaire, lues dans la feuille de composition ; par le numero de maillot quand les joueurs n'y sont pas nommes."""
    e, R = evenements(brut, comp, saison, ids, [34]), []
    for m, t, q in zip(e.match_id, e.team_id, e.qualifier_json):
        q = json.loads(q or "{}")
        if q.get("131") and q.get("130") and (q.get("30") or q.get("59")):
            qui = q["30"].split(", ") if q.get("30") else [maillots.get((m, t, float(n))) for n in q["59"].split(", ")]
            R += [(m, p, q["130"], c) for p, c in zip(qui, q["131"].split(", ")) if c != "0" and p]
    return pd.DataFrame(R, columns=["match_id", "player_id", "forme", "case"]).drop_duplicates(["match_id", "player_id"]).set_index(["match_id", "player_id"])

def postes(brut, jm):
    """Avant 2014/15 : postes relus dans les compositions, avec les etiquettes d'aujourd'hui."""
    vieux = jm.position.eq("Attacking Midfielder") & jm.position_side.isin(["Left", "Right"])      # quelques tournois ont garde les anciennes etiquettes plus tard
    vieux = vieux.groupby(jm.match_id).transform("any") | (jm.saison < ETIQUETTES_2014)
    if not vieux.any():
        return jm
    r = json.loads(REGLAGES.read_text(encoding="utf-8"))
    maillots = dict(zip(zip(jm.match_id, jm.team_id, jm.shirt_number), jm.player_id))
    parts = [compositions(brut, cp, sa, set(x.match_id), maillots) for (cp, sa), x in jm[vieux].groupby(["code", "season"]) if cp not in S.SELECTIONS_SUPP]
    C = pd.concat(parts) if parts else pd.DataFrame(columns=["forme", "case"])
    C = C.reindex(pd.MultiIndex.from_frame(jm[["match_id", "player_id"]]))
    nouveau = [r["cases"].get(str(f), {}).get(str(c)) for f, c in zip(C.forme, C.case)]
    ancien = [r["etiquettes"].get(f"{p}|{c}") for p, c in zip(jm.position, jm.position_side)]
    tit = jm.gameStarted.eq(1).to_numpy()
    fin = [f"{p}|{c}" if not v else (n or a or f"{p}|{c}") if t else "Substitute|" for v, n, a, p, c, t in zip(vieux, nouveau, ancien, jm.position, jm.position_side, tit)]
    jm["position"], jm["position_side"] = [f.split("|")[0] for f in fin], [f.split("|")[1] for f in fin]
    return jm

def dribbles(brut, jm):
    """Dribbles reussis par joueur et match : feuille de match, sinon evenements. Second resultat : la mesure existe-t-elle dans ce match ?"""
    st = pq.read_table(stats(brut), columns=["match_id", "player_id", "wonContest"], filters=[("match_id", "in", list(set(jm.match_id)))]).to_pandas().drop_duplicates(["match_id", "player_id"]).set_index(["match_id", "player_id"]).wonContest
    cle = pd.MultiIndex.from_frame(jm[["match_id", "player_id"]])
    v = pd.Series(st.reindex(cle).fillna(0).to_numpy(float), index=jm.index)
    total = v.groupby(jm.match_id).transform("sum")
    for (cp, sa), x in jm[total < 5].groupby(["code", "season"]):
        e = evenements(brut, cp, sa, set(x.match_id), [3])
        e = e[e.outcome == 1].groupby(["match_id", "player_id"]).size()
        q = jm.match_id.isin(set(e.index.get_level_values(0)) & set(x.match_id))
        v[q] = e.reindex(cle[q]).fillna(0).to_numpy(float)
    return v, v.groupby(jm.match_id).transform("sum") >= 5

def fa_cup(st, ids):
    """Ajoute les joueurs de Premier League en FA Cup avant 2016/17 : minutes, buts et passes decisives seulement."""
    c = pd.read_csv(FA_CUP)
    c = c[c.match_id.isin(set(ids) - set(st.match_id))]
    if c.empty:
        return st
    qui = st[st.competition == "EPL"].drop_duplicates(["player_id", "team_id"])[["player_id", "team_id", "team_name", "player_name", "first_name", "last_name"]]
    c = c.merge(qui, on=["player_id", "team_id"])
    c = c.assign(competition="FA_Cup", season=c.saison.astype(str) + "-" + (c.saison + 1).astype(str), position="Substitute", position_side="", team_formation="", gameStarted=0.0, minsPlayed=c.minutes.astype(float), goals=c.buts, goalAssist=c.passes)
    return pd.concat([st, c.reindex(columns=st.columns)], ignore_index=True)

def passes(jm):
    """Passes decisives des coupes et du Portugal, absentes d'Opta : jamais moins que ce qu'Opta donne."""
    p = pd.read_csv(PASSES, dtype={"match_id": str, "player_id": str}).set_index(["match_id", "player_id"]).passes
    jm["passes_d"] = np.maximum(jm.passes_d, p.reindex(pd.MultiIndex.from_frame(jm[["match_id", "player_id"]])).fillna(0).to_numpy())
    return jm

def voisins(brut, ids, s):
    """Titulaires sans poste connu de la saison (Portugal 2011/12) : leur poste des deux saisons suivantes, a defaut de la precedente."""
    t = pq.read_table(stats(brut), columns=["match_id", "player_id", "season", "position", "position_side"], filters=[("player_id", "in", list(ids)), ("season", "in", [f"{a}-{a + 1}" for a in (s - 1, s + 1, s + 2)])]).to_pandas()
    t = t[~t.position.isin(["", "Substitute"])]
    r = json.loads(REGLAGES.read_text(encoding="utf-8"))["etiquettes"]
    x = [r.get(k, k).split("|") if int(a[:4]) < ETIQUETTES_2014 else k.split("|") for k, a in zip(t.position + "|" + t.position_side, t.season)]
    t["position"], t["position_side"] = [a for a, _ in x], [b for _, b in x]
    return t.assign(proche=t.season.str[:4].astype(int).map({s + 1: 0, s + 2: 1, s - 1: 2}))

def apprend(brut):
    A = []
    for cp in S.L5:
        for a in range(2012, 2019):
            sa = f"{a}-{a + 1}"
            s = pq.read_table(stats(brut), columns=["match_id", "player_id", "position", "position_side"], filters=[("competition", "==", cp), ("season", "==", sa)]).to_pandas().drop_duplicates(["match_id", "player_id"])
            A.append(s.set_index(["match_id", "player_id"]).join(compositions(brut, cp, sa, set(s.match_id)), how="inner").assign(a=a))
    A = pd.concat(A)
    A = A[~A.position.isin(["", "Substitute"])]
    A["pc"] = A.position + "|" + A.position_side
    mode = lambda v: v.value_counts().index[0]
    N = A[A.a >= ETIQUETTES_2014]
    n = N.groupby(["forme", "case"]).pc.agg(["size", mode]).set_axis(["n", "pc"], axis=1)
    cases = {}
    for (f, c), x in n[n.n >= 30].iterrows():
        cases.setdefault(f, {})[c] = x.pc
    V = A[A.a < ETIQUETTES_2014]
    V = V.assign(n=[cases.get(f, {}).get(c) for f, c in zip(V.forme, V.case)]).dropna(subset=["n"])
    q = V.groupby("pc").n.agg(["size", mode]).set_axis(["n", "nv"], axis=1)
    xm = pd.read_parquet(S.telecharge(brut, "opta_xmetrics.parquet", S.OPTA), columns=["competition", "season", "xa"])
    vrai = brute = 0.0
    for cp in S.L5:
        ids = pq.read_table(stats(brut), columns=["match_id"], filters=[("competition", "==", cp), ("season", "==", "2015-2016")]).to_pandas().match_id.unique()
        brute += recompte(brut, cp, "2015-2016", ids).xa_brute.sum()
        vrai += xm.xa[(xm.competition == cp) & (xm.season == "2015-2016")].sum()
    REGLAGES.write_text(json.dumps({"echelle_xa": round(vrai / brute, 4), "cases": cases, "etiquettes": q.nv[q.n >= 30].to_dict()}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("echelle xA", round(vrai / brute, 4), "| formations", len(cases), "|", q[q.n >= 30].to_string())

def apprend_corrections(brut):
    """Dresse une fois pour toutes la liste des erreurs de la source, 2011/12 a 2019/20."""
    comps, saisons = [*S.NOMS, *S.AJOUTS], [f"{a}-{a + 1}" for a in range(2011, 2020)]
    I, V = [], {}
    su = pq.read_table(S.telecharge(brut, "opta_events.parquet", S.OPTA), columns=["match_id", "player_off_id", "competition", "season"], filters=[("event_type", "==", "substitution"), ("competition", "in", comps), ("season", ">=", "2011"), ("season", "<", "2020-2021")]).to_pandas()
    double = su[su.duplicated(["match_id", "player_off_id"], keep=False)]
    for cp in comps:
        if cp in S.TOURNOIS:
            continue
        f = S.telecharge(brut, f"events_{cp}.parquet", S.OPTA)
        q = pq.read_table(f, columns=["match_id", "team_id", "player_id", "type_id", "minute", "second"], filters=[("match_id", "in", list(double.match_id[double.competition == cp])), ("type_id", "in", [18, 19])]).to_pandas() if (double.competition == cp).any() else pd.DataFrame()
        for m, x in q.groupby("match_id") if len(q) else ():
            x = x.sort_values(["team_id", "minute", "second"], kind="stable")
            a, b = x[x.type_id == 18], x[x.type_id == 19]
            if len(a) == len(b) and (a.team_id.to_numpy() == b.team_id.to_numpy()).all() and a.player_id.is_unique:      # l'ordre de deux changements simultanes ne change rien
                V[m] = [[int(i) + 1, e, on or "", off or ""] for i, e, on, off in zip(a.minute, a.team_id, b.player_id, a.player_id)]
        for sa in saisons:
            e = pq.read_table(f, columns=["match_id", "team_id", "player_id", "player_name"], filters=[("season", "==", sa), ("type_id", "in", UTILES)]).to_pandas().fillna("").drop_duplicates()
            if e.empty:
                continue
            s = pq.read_table(stats(brut), columns=["match_id", "team_id", "player_id", "player_name", "position"], filters=[("competition", "==", cp), ("season", "==", sa)]).to_pandas().drop_duplicates(["match_id", "player_id"])
            vus, feuille = set(zip(e.match_id, e.player_id)), set(zip(s.match_id, s.player_id))
            s = s[s.match_id.isin(e.match_id) & np.array([k not in vus for k in zip(s.match_id, s.player_id)], bool)]
            e = e[e.team_id.ne("") & np.array([k not in feuille for k in zip(e.match_id, e.player_id)], bool)]
            muets = {k: x for k, x in s.groupby(["match_id", "team_id"])}
            for (m, t), x in e.groupby(["match_id", "team_id"]):
                L = muets.get((m, t))
                if L is None:
                    continue
                libres = dict(zip(L.player_id, L.player_name))
                for i, n in zip(x.player_id, x.player_name):
                    j = [k for k, v in libres.items() if n and S.norm(v) == S.norm(n)]
                    tit = [k for k in L.player_id[L.position != "Substitute"] if k in libres]
                    j = j if len(j) == 1 else tit if len(tit) == 1 and x.player_id.nunique() == 1 else []      # sinon : le seul titulaire sans aucune action
                    if j:
                        I.append([m, t, i, j[0]])
                        libres.pop(j[0])
    CORRECTIONS.write_text(json.dumps({"identifiants": I, "changements": V}, separators=(",", ":")), encoding="utf-8")
    print(len(I), "identifiants,", len(V), "matchs aux changements relus, sur", double.match_id.nunique())

if __name__ == "__main__":
    import argparse
    from pathlib import Path
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("quoi", choices=["apprend", "corrections"])
    a.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    x = a.parse_args()
    (apprend if x.quoi == "apprend" else apprend_corrections)(x.brut)
