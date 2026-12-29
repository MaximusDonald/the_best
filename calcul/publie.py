"""Votes, palmares et fichiers de l'application, avec la meme methode pour toutes les saisons. Appele par calcul/toutes.py."""
import json, re

import numpy as np
import pandas as pd

import analyse
import niveau
import palmares as PAL
import saison as S
import votants as V
from prix import PRIX, RECORDS

AVANT_2012 = {"Lionel Messi": 47.88, "Cristiano Ronaldo": 21.60, "Xavi": 9.23, "Andrés Iniesta": 6.01, "Wayne Rooney": 2.31, "Luis Suárez": 1.48, "Diego Forlán": 1.43, "Samuel Eto'o": 1.34, "Iker Casillas": 1.29, "Neymar": 1.12, "Mesut Özil": 0.76, "Wesley Sneijder": 0.72, "Thomas Müller": 0.64,
              "David Villa": 0.53, "Bastian Schweinsteiger": 0.50, "Xabi Alonso": 0.48, "Sergio Agüero": 0.48, "Eric Abidal": 0.36, "Dani Alves": 0.34, "Karim Benzema": 0.34, "Cesc Fàbregas": 0.29, "Nani": 0.26, "Gerard Piqué": 0.22}      # FIFA Ballon d'Or 2011, en %
COLONNES = ["merite", "buts_10", "passes_10", "titre_championnat", "ligue_des_champions", "matchs_elim_C1", "matchs_elim_selection", "coupe_du_monde", "titre_continental",
            "prix_meilleur_joueur", "meilleur_passeur", "renommee", "elo_club", "defenseur", "milieu", "saison_vide"]      # choisies a l'etape 4
COUPE_LIGUE = {"Coupe de la Ligue anglaise": dict(zip(range(2011, 2026), ["liverpool", "swansea", "manchester city", "chelsea", "manchester city", "manchester united"] + ["manchester city"] * 4 + ["liverpool", "manchester united", "liverpool", "newcastle", "manchester city"])),
               "Coupe de la Ligue": {2011: "marseille", 2012: "saint etienne", **{a: "paris saint germain" for a in (2013, 2014, 2015, 2016)}, 2017: "paris saint germain", 2018: "strasbourg", 2019: "paris saint germain"}}
LIGUE_NATIONS = {2018: ("2019-06", "portugal"), 2021: ("2021-10", "france"), 2022: ("2023-06", "spain"), 2024: ("2025-06", "portugal")}
# Dans le groupe sans jouer, ou matchs absents de la source
COMPLEMENT = {2018: {"Ligue des nations": ["Cristiano Ronaldo", "Bernardo Silva", "Raphaël Guerreiro"]}, 2021: {"Ligue des nations": ["Moussa Diaby"]}, 2025: {"Coupe du monde": ["Alejandro Grimaldo"]}}
TITRES_SEL = {"FIFA World Cup": "Coupe du monde", "UEFA Euro": "Euro", "Copa America": "Copa América", "African Cup of Nations": "Coupe d'Afrique des nations"}

def nombre(v):
    """Points entiers, ou pourcentage des votes de la FIFA (2012 a 2015)."""
    return int(v) if float(v).is_integer() else round(float(v), 2)

def modele(D, eds, cols=COLONNES):
    """Regularisation et coefficients appris sur les editions `eds`."""
    cv = {r: np.mean([V.note(D, k, cols, V.apprend(D, [q for q in eds if q != k], cols, r))["entropie"] for k in eds]) for r in V.REGS}
    r = min(cv, key=cv.get)
    return r, V.apprend(D, eds, cols, r)

def votes_prevus(O):
    officiels, D, precedent = V.votes(), {}, AVANT_2012
    for s in sorted(O):
        if s == 2019:                                        # pas de vote : renommee tiree de l'edition 2019
            D[s] = {**dict(zip(("X", "noms", "trouve", "info"), V.tableau(O[s], s, officiels[2018]))), "y": None}
        else:
            D[s] = V.jeu(O[s], s, officiels, precedent)
            precedent = officiels[s]
    r, b = modele(D, V.EDITIONS)
    sans = {s: modele(D, [k for k in V.EDITIONS if k != s]) for s in V.EDITIONS}
    J = np.exp([x[1] for x in sans.values()])
    N = {s: V.note(D, s, COLONNES, sans[s][1]) for s in V.EDITIONS}
    anciennes = [s for s in D if s < min(V.EDITIONS)]        # editions 2012 a 2017 : jamais utilisees pour apprendre, donc prevues par le modele complet
    N.update({s: V.note(D, s, COLONNES, b) for s in anciennes})
    m = {"version": "votants v2, meme merite pour toutes les saisons", "editions": [s + 1 for s in V.EDITIONS], "colonnes": COLONNES, "coefficients": [round(float(x), 5) for x in b], "regularisation": r,
         "multiplicateurs": {k: round(float(np.exp(x)), 2) for k, x in zip(COLONNES, b)}, "extremes_sans_une_edition": {k: [round(float(J[:, i].min()), 2), round(float(J[:, i].max()), 2)] for i, k in enumerate(COLONNES)},
         "erreur_hors_edition": round(float(np.mean([N[s]["entropie"] for s in V.EDITIONS])), 3), "rang_du_vainqueur": {s + 1: N[s]["rang_vainqueur"] for s in V.EDITIONS}, "top10_communs": {s + 1: N[s]["top10"] for s in V.EDITIONS},
         "editions_2012_2017": {s + 1: {"erreur": round(N[s]["entropie"], 3), "rang_du_vainqueur": N[s]["rang_vainqueur"], "top10_communs": N[s]["top10"], "prevu": N[s]["prevu"]} for s in anciennes}}
    (S.MODELES / "m3_v2.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    out = {}
    for s, x in D.items():
        p = pd.Series(V.part(x["X"][COLONNES].to_numpy(float), sans[s][1] if s in sans else b), index=x["X"].index)
        if s == 2019:
            out[s] = {"part": p, "points": {}, "rang_officiel": {}, "officiel": [], "votants": {"statut": "annulee", "mesures": None, "correlation_merite": None}}
            continue
        classes = sorted(officiels[s].items(), key=lambda k: -k[1])
        off = [{"rang": k + 1, "nom": n, "points": nombre(v), "id": i, "evalue": i is not None} for k, (n, v) in enumerate(classes) for i in [None if n in x["absents"] else x["trouve"](n)]]
        pts = {o["id"]: o["points"] for o in off if o["id"]}
        nommes = list(pts)
        corr = lambda a: round(float(pd.Series(a).corr(pd.Series([pts[i] for i in nommes]), method="spearman")), 2)
        out[s] = {"part": p, "points": pts, "rang_officiel": {o["rang"]: o["id"] for o in off if o["id"]}, "officiel": off,
                  "votants": {"statut": "hors_edition" if s in sans else "ancienne", "mesures": {"entropie": round(N[s]["entropie"], 3), "correlation_nommes": corr([p[i] for i in nommes]), "top10_communs": N[s]["top10"], "rang_donne_au_vainqueur": N[s]["rang_vainqueur"]},
                              "correlation_merite": corr([O[s]["t"].score[i] for i in nommes])}}
    return out, m, D

def joueurs_ligue_nations(brut, s):
    if s not in LIGUE_NATIONS:
        return set()
    mois, pays = LIGUE_NATIONS[s]
    f = pd.read_parquet(S.telecharge(brut, "opta_fixtures.parquet", S.OPTA), columns=["match_id", "match_date", "competition"])
    ids = list(f[f.competition.eq("UEFA_Nations_League") & f.match_date.astype(str).str.startswith(mois)].match_id)
    p = S.pq.read_table(S.telecharge(brut, "opta_player_stats.parquet", S.OPTA), columns=["player_id", "team_name", "minsPlayed"], filters=[("match_id", "in", ids)]).to_pandas()
    return set(p[(p.minsPlayed > 0) & p.team_name.map(S.norm).eq(pays)].player_id)

def palmares(o, s, x, ident, brut):
    """Titres : au moins 450 minutes avec le club, ou un match joue dans le tournoi avec la selection."""
    d, M = o["d"], o["matchs"]
    noms = {**dict(zip(M.home_team_id, M.home_team)), **dict(zip(M.away_team_id, M.away_team))}
    grands = set(M[M.competition.isin(S.LIGUES)].home_team_id)
    par = d[d.type == "club"].groupby(["player_id", "team_id"]).minutes.sum()
    mes = par[par >= 450].reset_index().groupby("player_id").team_id.agg(set)
    champ = {v: k for k, v in x["info"]["champions"].items()} if "info" in x else {v: k for k, v in x["champions"].items()}
    T = [(cp, f"^{re.escape(S.norm(n))}$") for n, cp in champ.items()] + [("Ligue des champions", PAL.C1[s])] + list(zip(("Ligue Europa", "Ligue Conférence"), PAL.EUROPE[s]))
    T += list(zip(("FA Cup", "Coupe du Roi", "Coupe d'Allemagne", "Coupe d'Italie", "Coupe de France"), PAL.COUPES[s])) + [(n, q[s]) for n, q in COUPE_LIGUE.items() if s in q]
    ldn = joueurs_ligue_nations(brut, s)
    out = {i: {"club": [n for n, c in T if any(k in grands and re.search(c, S.norm(noms[k])) for k in mes.get(i, ()))], "selection": [], "prix": [], "records": []} for i in ident}
    sel = d[d.type == "selection"]
    for cp, c in PAL.SELECTIONS.get(s, {}).items():
        for i in set(sel[(sel.competition == cp) & sel.team_name.map(S.norm).str.contains(c)].player_id) & out.keys():
            out[i]["selection"].append(TITRES_SEL[cp])
    for i in ldn & out.keys():
        out[i]["selection"].append("Ligue des nations")
    for titre, L in COMPLEMENT.get(s, {}).items():
        for i in {x["trouve"](n) for n in L} & out.keys():
            if titre not in out[i]["selection"]:
                out[i]["selection"].append(titre)
    absents = []
    for titre, L in PRIX.get(s, {}).items():
        for n in L.split(";"):
            i = x["trouve"](n)
            if i in out:
                out[i]["prix"].append(titre.replace("de Ligue des champions", "de la Ligue des champions").replace("de La Liga", "de la Liga"))
            else:
                absents.append(f"{titre} : {n}")
    for n, texte in RECORDS.get(s, {}).items():
        i = x["trouve"](n)
        if i in out:
            out[i]["records"].append(texte)
        else:
            absents.append(f"record : {n}")
    if absents:
        print("  palmares, joueurs absents de l'export :", "; ".join(absents))
    return {ident[i]: {k: v for k, v in q.items() if v} for i, q in out.items() if any(q.values())}

def tout(O, courante, oc, brut):
    votes, m, D = votes_prevus(O)
    print("Votants : erreur hors edition", m["erreur_hors_edition"], "| rang donne au vainqueur", list(m["rang_du_vainqueur"].values()), "|", m["multiplicateurs"])
    niveau.regle({s: o["apports"] for s, o in O.items()})
    etat, T, N, A = niveau.vide(), {}, {}, {}
    volet = lambda o, s: niveau.volet(etat, o["apports"], s, o["avancement"], json.loads(niveau.FICHIER.read_text(encoding="utf-8")))
    for s, o in O.items():
        ident = S.exporte(o, s, S.DONNEES, etat, brut, votes[s])
        N[s] = volet(o, s)
        etat = niveau.avance(etat, o["apports"], s)
        tous = S.noms_usuels(o["jm"])[1]
        A[s] = palmares(o, s, D[s], {**{i: tous[i] for i in o["t"].index}, **ident}, brut)
        T[s] = {i: x for i, x in A[s].items() if i in set(ident.values())}
    (S.DONNEES / "trophees.json").write_text(json.dumps(T, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    niveau.ecrit_depart(etat, courante)
    S.exporte(oc, courante, S.DONNEES, etat, brut)
    analyse.passe(O, N, votes, A, S.DONNEES)
    analyse.cours(oc, courante, volet(oc, courante), S.DONNEES)
