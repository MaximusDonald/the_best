"""Merite d'une saison, terminee ou en cours, avec les donnees Opta. Modeles de la v1, sans reentrainement ; OPTIONS ajoute les choix de la v2 (docs/plan.md, etape 5).

    python calcul/saison.py 2026                     saison 2026/27 a ce jour
    python calcul/saison.py 2025 --jusqu-a 2025-12-27   la saison 2025/26 telle qu'on l'aurait vue ce jour-la

Ecrit application/web/donnees/saison_{s}.json et complete postes.json. Les fichiers bruts restent dans --brut et ne sont jamais publies.
"""
import argparse, json, math, os, re, shutil, sys, time, unicodedata, urllib.request, warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve
from scipy.stats import poisson

warnings.filterwarnings("ignore", category=FutureWarning)

RACINE = Path(__file__).resolve().parent.parent
DONNEES, MODELES = RACINE / "application" / "web" / "donnees", RACINE / "modeles"
OPTA = "https://github.com/peteowen1/pannadata/releases/download/opta-latest/"
CLUBELO = "https://raw.githubusercontent.com/xgabora/Club-Football-Match-Data-2000-2025/main/data/"
SELECTIONS = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
L5 = {"EPL": "Premier League", "La_Liga": "La Liga", "Serie_A": "Serie A", "Bundesliga": "Bundesliga", "Ligue_1": "Ligue 1"}
CINQ = list(L5.values())
AUTRES = {"Primeira_Liga": "Liga Portugal", "Eredivisie": "Eredivisie",
          "Brazilian_Serie_A": "Serie A Brésil", "Argentine_Liga_Profesional": "Liga Profesional Argentina",
          "Saudi_League": "Saudi Pro League", "MLS": "MLS"}
LIGUES = CINQ + list(AUTRES.values())
TOURNOIS = {"World_Cup": "FIFA World Cup", "UEFA_Euros": "UEFA Euro", "Copa_America": "Copa America", "AFCON": "African Cup of Nations"}
SELECTIONS_SUPP = {
    "UEFA_Nations_League": "UEFA Nations League",
    "UEFA_Euro_Qualifiers": "Éliminatoires Euro",
    "UEFA_WC_Qualifiers": "Éliminatoires Mondial (UEFA)",
    "CONMEBOL_WC_Qualifiers": "Éliminatoires Mondial (CONMEBOL)",
    "CAF_WC_Qualifiers": "Éliminatoires Mondial (CAF)",
    "AFC_WC_Qualifiers": "Éliminatoires Mondial (AFC)",
    "Concacaf_WC_Qualifiers": "Éliminatoires Mondial (Concacaf)",
    "AFCON_Qualifiers": "Éliminatoires CAN",
    "Asian_Cup_Qualifiers": "Éliminatoires Coupe d'Asie",
}
NOMS = {**L5, **AUTRES, "UCL": "Ligue des champions", **TOURNOIS}
COUPES = {"FA_Cup": "FA Cup", "Copa_del_Rey": "Coupe du Roi", "DFB_Pokal": "Coupe d'Allemagne", "Coppa_Italia": "Coupe d'Italie", "Coupe_de_France": "Coupe de France", "League_Cup": "Coupe de la Ligue anglaise",
          "KNVB_Beker": "Coupe des Pays-Bas", "Taca_de_Portugal": "Coupe du Portugal", "Taca_da_Liga": "Coupe de la Ligue portugaise"}
SUPERCOUPES = {"Supercopa": "Supercoupe d'Espagne", "Trophee_Champions": "Trophée des champions", "UEFA_Super_Cup": "Supercoupe d'Europe", "FIFA_Intercontinental_Cup": "Coupe intercontinentale", "Club_World_Cup": "Coupe du monde des clubs"}
EUROPE = {"UEL": "Ligue Europa", "Conference_League": "Ligue Conférence",
          "CONMEBOL_Libertadores": "Copa Libertadores", "AFC_Champions_League_Elite": "AFC Champions League"}
AJOUTS = {**COUPES, **SUPERCOUPES, **EUROPE, **SELECTIONS_SUPP}
CALENDRIER_ANNUEL = {"MLS", "Brazilian_Serie_A", "Argentine_Liga_Profesional", "CONMEBOL_Libertadores", "AFC_Champions_League_Elite"}
# Merite v2 : chaque ajout peut etre coupe. Tous a False : version B de l'etape 1, qui retrouve la v1.
V1 = {"coupes": False, "europe": False, "xg_partout": False, "penalty_obtenu": False, "sans_biais": False, "postes_melanges": False}
OPTIONS = {k: True for k in V1}                           # choix gardes aux etapes 5, 5 bis et 5 ter, les memes pour toutes les saisons
MINUTES_PLEINES, MINUTES_M1 = 1800, 900
R = json.loads((MODELES / "opta_reglages.json").read_text(encoding="utf-8"))
B = {k: np.array(v) for k, v in R["poisson"].items()}
OFF = {**{c: 0.0 for c in AUTRES.values()}, **R["niveau_championnats"]}
_fac_def = R.get("facteur_ligues", {})
FACTEUR = {**{c: _fac_def.get(c, R["facteur_autres_championnats"]) for c in AUTRES.values()},
           "Coupe des Pays-Bas": 0.77, "Coupe du Portugal": 0.77, "Coupe de la Ligue portugaise": 0.77,
           "Copa Libertadores": 0.72, "AFC Champions League": 0.55}      # mesure sur les transferts vers les cinq grands (plan, V3.2 & AG-5)
DECALAGE = R.get("decalage_ligues", {})                    # decalage additif par 90 min mesure sur transferts 2015-2021 (3.1c)
DIVISIONS = R.get("divisions_inferieures", 0.0)            # clubs hors des cinq championnats, en coupe nationale
XG_TOURNOIS = {("FIFA World Cup", 2017), ("FIFA World Cup", 2022), ("UEFA Euro", 2020), ("UEFA Euro", 2023), ("Copa America", 2023), ("African Cup of Nations", 2023)}
INTERVALLES = {"part_xg": [0.25, 0.75], "rho": [0.2, 0.8], "alpha": [0.0, 3.0], "coef_construction": [0.0, 0.5], "coef_penalty": [0.25, 0.75], "gamma": [0.5, 1.5], "force_m1": [0.5, 1.5], "coef_prevention": [0.5, 1.5], "coef_def": [0.0, 1.0]}
CENTRE = {k: sum(v) / 2 for k, v in INTERVALLES.items()}
POIDS_TOUR = {"club": (1.5, 1.75, 2.0, 2.5, 3.0, 4.0), "mondial": (2.0, 2.25, 2.5, 3.0, 3.5, 5.0), "continent": (1.6, 1.8, 2.0, 2.4, 2.8, 4.0),
              "nations": (1.0, 1.15, 1.25, 1.5, 1.75, 2.25), "qualifs": (1.0, 1.25, 1.25, 1.25, 1.25, 1.25), "mondial_clubs": (1.25, 1.5, 1.75, 2.0, 2.5, 3.25),
              "libertadores": (1.0, 1.25, 1.5, 1.75, 2.25, 3.0), "afc_cl": (1.0, 1.25, 1.4, 1.6, 2.0, 2.5),
              "coupe": (0.5, 0.5, 0.75, 1.0, 1.25, 2.0), "coupe_ligue": (0.5, 0.5, 0.5, 0.75, 1.0, 1.5), "supercoupe": (1.0, 1.0, 1.0, 1.0, 1.0, 1.25), "super_europe": (1.25, 1.25, 1.25, 1.25, 1.25, 1.5),
              "europa": (1.0, 1.25, 1.5, 1.75, 2.25, 3.0), "conference": (0.75, 1.0, 1.1, 1.25, 1.5, 2.0), "can": (1.3, 1.5, 1.75, 2.15, 2.6, 3.25)}
def genre(c):
    return ("mondial" if c == "FIFA World Cup" else "can" if c == "African Cup of Nations" else "continent" if c in TOURNOIS.values() else "nations" if c == "UEFA Nations League"
            else "qualifs" if c in SELECTIONS_SUPP.values() else "mondial_clubs" if c == "Coupe du monde des clubs"
            else "libertadores" if c == "Copa Libertadores" else "afc_cl" if c == "AFC Champions League"
            else "coupe_ligue" if c in ("Coupe de la Ligue anglaise", "Coupe de la Ligue portugaise") else "coupe" if c in COUPES.values()
            else "super_europe" if c in ("Supercoupe d'Europe", "Coupe intercontinentale") else "supercoupe" if c in SUPERCOUPES.values()
            else "europa" if c == "Ligue Europa" else "conference" if c == "Ligue Conférence" else "club")
REG, REG_DEF, ECHELLE, N_CTRL = 120, 180, 0.5, 7
INTERVALLES = {**INTERVALLES, "coef_prevention": [0.5, 1.5], "coef_def": [0.0, 1.0]}
CENTRE = {k: sum(v) / 2 for k, v in INTERVALLES.items()}
PENTE = np.exp(B["club"][0]) * B["club"][1] / 400
GRAND = {"Goalkeeper": "Goalkeeper", "Centre-Back": "Defender", "Left-Back": "Defender", "Right-Back": "Defender", "Defensive Midfield": "Midfield", "Central Midfield": "Midfield",
         "Attacking Midfield": "Midfield", "Left Midfield": "Midfield", "Right Midfield": "Midfield", "Left Winger": "Attack", "Right Winger": "Attack", "Centre-Forward": "Attack"}

def norm(t):
    t = str(t).translate(str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ð": "d", "ı": "i", "ß": "ss", "æ": "ae"}))
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).strip()

UTILISES = set()                                             # fichiers sources lus depuis le debut du calcul (manifeste, cache)
def telecharge(brut, nom, base):
    f = brut / nom
    UTILISES.add(f)
    if f.exists():
        return f
    url, tmp = base if base.endswith("results.csv") else base + nom, f.with_name(f"{f.name}.{os.getpid()}.part")
    for essai in range(8):                                   # reprise HTTP Range si .part existe deja
        try:
            offset = tmp.stat().st_size if tmp.exists() else 0
            req = urllib.request.Request(url, headers={"Range": f"bytes={offset}-"} if offset > 0 else {})
            with urllib.request.urlopen(req, timeout=120) as r:
                reprise = (r.status == 206) and offset > 0
                cl = r.headers.get("Content-Length")
                attendu = (offset + int(cl)) if (reprise and cl) else (int(cl) if cl else 0)
                with open(tmp, "ab" if reprise else "wb") as g:
                    shutil.copyfileobj(r, g, 1 << 20)
            if attendu and tmp.stat().st_size != attendu:
                raise OSError(f"fichier incomplet : {tmp.stat().st_size} octets sur {attendu}")
            tmp.rename(f)
            return f
        except OSError as e:
            erreur = e
            print(f"Telechargement de {nom}, essai {essai + 1} : {e}", flush=True)
            time.sleep(10 * min(essai + 1, 4))
    print(f"::error::Telechargement impossible de {nom} : {erreur}")
    sys.exit(1)

def lam(g, a, b, t=0.0):
    return np.exp(B[g][0] + B[g][1] * (np.asarray(a) - np.asarray(b)) / 400 + B[g][2] * np.asarray(t))

# ---------- matchs et tours ----------
def tours_europe(x, a, cp):
    """Tours d'une coupe d'Europe (rangs 0 a 5), par structure des confrontations quand la phase finale est complete, sinon par la date."""
    adv = pd.concat([x[["home_team_id", "away_team_id"]].set_axis(["e", "a"], axis=1), x[["away_team_id", "home_team_id"]].set_axis(["e", "a"], axis=1)]).groupby("e").a.nunique()
    ligue = adv[adv > 3].index                               # phase de ligue ou de poules : plus de 3 adversaires distincts
    md = x.date.dt.month * 100 + x.date.dt.day + np.where(x.date.dt.year > a, 0, -2000)
    if a == 2019:                                            # saison interrompue : fin de tournoi en aout 2020
        q, d, f = (810, 818, 823) if cp == "UCL" else (810, 815, 821)
        t = np.select([md >= f, md >= d, md >= q, md >= 301, md >= 205], [5, 4, 3, 2, 1], 0)
        fin = md >= f
    else:
        t = np.select([md >= 422, md >= 401, md >= 301, md >= 205], [4, 3, 2, 1], 0)
        fin = (x.date == x.date.max()) & (md >= (505 if a < 2017 else 515))
        if a == 2011:                                        # quarts et demies plus tot cette annee-la
            t = np.select([md >= 417, md >= 327], [4, 3], t)
    if cp == "UCL" and a < 2024:                             # pas de barrages : les 8es commencent en fevrier
        t = np.where(t == 1, 2, t)
    t = np.where(fin & (fin.sum() == 1), 5, t)
    if len(ligue):
        en_poule = x.home_team_id.isin(ligue) & x.away_team_id.isin(ligue) & (t == 0)
        t = np.where(en_poule, 0, t)
    return t

# Debut habituel des 8es, quarts et demies (mois x 100 + jour, + 1200 apres le Nouvel An) : sert tant que la coupe n'est pas finie
TOURS_COUPE = {"DFB_Pokal": (1201, 1401, 1601), "Coppa_Italia": (1201, 1401, 1501), "Copa_del_Rey": (1310, 1401, 1409), "FA_Cup": (1425, 1515, 1615),
               "Coupe_de_France": (1401, 1425, 1601), "League_Cup": (1020, 1210, 1304), "KNVB_Beker": (1315, 1401, 1501), "Taca_de_Portugal": (1215, 1315, 1415), "Taca_da_Liga": (1215, 1301, 1320)}
def tours_coupe(x, a, cp):
    """Tours d'une coupe : en remontant depuis la finale si elle est jouee, sinon par la date."""
    paire = [frozenset(p) for p in zip(x.home_team_id, x.away_team_id)]
    x = x.assign(paire=paire)
    q = x.groupby("paire").agg(a=("date", "min"), b=("date", "max")).sort_values("b")
    if x.home_score.notna().all() and 2 <= q.b.iloc[-1].month <= 8 and q.b.iloc[-1].year > a and (q.b == q.b.iloc[-1]).sum() == 1:
        dist = {}
        for p in reversed(list(q.index)):
            suite = [k for k in dist if k & p and q.a[k] > q.b[p]]
            dist[p] = dist[min(suite, key=lambda k: q.a[k])] + 1 if suite else (0 if not dist else 9)
        return np.array([max(5 - dist[p], 0) if dist[p] <= 3 else 0 for p in x.paire])
    md = x.date.dt.month * 100 + x.date.dt.day + np.where(x.date.dt.year > a, 1200, 0)
    return np.select([md >= k for k in TOURS_COUPE[cp][::-1]], [4, 3, 2], 0)

def calendrier(brut, s, jusqu_a, options=V1):
    """Tous les matchs de s-3 a s. Apres `jusqu_a`, les scores sont effaces : ces matchs restent a jouer."""
    import complements
    import historique_2008
    fx = pd.read_parquet(telecharge(brut, "opta_fixtures.parquet", OPTA), columns=["match_id", "match_date", "match_status", "home_team", "away_team", "home_team_id", "away_team_id", "home_score", "away_score", "competition", "season"])
    fx = complements.calendrier(brut, fx)
    espn_fx = historique_2008.fixtures(brut, range(s - 3, s + 1))
    if not espn_fx.empty:
        remplace = set(zip(espn_fx.competition, espn_fx.season)) - {("UCL", "2010-2011"), ("UEL", "2010-2011")}
        fx = fx[[(k not in remplace) and ((se >= "2010-2011") or cp not in ("Eredivisie", "Primeira_Liga")) for cp, se in zip(fx.competition, fx.season) for k in [(cp, se)]]]
        espn_fx = espn_fx[[k in remplace for k in zip(espn_fx.competition, espn_fx.season)]]
        if not espn_fx.empty:
            fx = pd.concat([fx, espn_fx], ignore_index=True)
    fx["date"] = pd.to_datetime(fx.match_date.astype(str).str[:10])
    for k in ("home_score", "away_score"):
        fx[k] = pd.to_numeric(fx[k], errors="coerce")
        fx.loc[(fx.date > jusqu_a) | ~fx.match_status.isin(["Played", "Awarded"]), k] = np.nan
    fx = fx[~fx.match_status.eq("Cancelled")].drop_duplicates("match_id").sort_values(["date", "match_id"])
    noms = {**NOMS, **({**COUPES, **SUPERCOUPES, **SELECTIONS_SUPP} if options["coupes"] else {}), **(EUROPE if options["europe"] else {})}
    mt = fx[fx.competition.isin(noms)].copy()
    debut = mt.groupby(["competition", "season"]).date.transform("min")
    saison_match = (mt.date.dt.year - (mt.date.dt.month < 8)).astype(str)
    saison_debut = (debut.dt.year - (debut.dt.month < 8)).astype(str)
    mt["saison"] = np.where(mt.competition.isin(TOURNOIS), saison_debut, np.where(mt.competition.isin({*SELECTIONS_SUPP, "Club_World_Cup", *CALENDRIER_ANNUEL}), saison_match, mt.season.str[:4])).astype(int)
    mt = mt[mt.saison.between(s - 3, s) & (~mt.competition.isin(AJOUTS) | mt.saison.eq(s))].copy()
    mt["type"], mt["tour"] = np.where(mt.competition.isin({*TOURNOIS, *SELECTIONS_SUPP}), "selection", "club"), 0
    hors = []
    for (cp, a), x in mt[mt.competition.isin(["UCL", *TOURNOIS, *AJOUTS])].groupby(["competition", "saison"]):
        x = x.sort_values(["date", "match_id"])
        if cp in ("UCL", "UEL", "Conference_League"):         # par la date : marche aussi quand la suite n'est pas encore tiree au sort
            x = x[x.date >= (pd.Timestamp(a, 9, 3) if a != 2020 else pd.Timestamp(2020, 10, 15))]
            hors += [i for i in mt.index[(mt.competition == cp) & (mt.saison == a)] if i not in set(x.index)]
            mt.loc[x.index, "tour"] = tours_europe(x, a, cp)
            continue
        if cp in ("CONMEBOL_Libertadores", "AFC_Champions_League_Elite"):
            n = len(x)
            plan = [(5, 1), (4, 4), (3, 8), (2, 16)] if n >= 80 else []
            reste = list(x.index)
            for rang, k in plan:
                mt.loc[reste[-k:], "tour"] = rang
                reste = reste[:-k]
            continue
        if cp in AJOUTS:
            if cp in SELECTIONS_SUPP:
                if cp == "UEFA_Nations_League" and len(x) <= 8:
                    mt.loc[x.index, "tour"] = np.where(np.arange(len(x)) >= len(x) - 2, 5, 4)
                continue
            if cp == "Club_World_Cup":
                n = len(x)
                plan = [(5, 1), (4, 2), (3, 4), (2, 8)] if n >= 60 else []
                reste = list(x.index)
                for rang, k in plan:
                    mt.loc[reste[-k:], "tour"] = rang
                    reste = reste[:-k]
                continue
            mt.loc[x.index, "tour"] = tours_coupe(x, a, cp) if cp in COUPES else np.where(np.arange(len(x)) == len(x) - 1, 5, 4) if cp != "FIFA_Intercontinental_Cup" or x.date.max().month == 12 else 4
            continue
        n = len(x)
        plan = [(5, 1)] + ([(0, 1)] if cp != "UEFA_Euros" else []) + [(4, 2), (3, 4)] + ([(2, 8)] if cp != "Copa_America" else []) + ([(1, 16)] if n > 100 else [])
        if x.home_score.isna().any() and (x.date.max() - x.date.min()).days < 20:
            plan = []                                     # tournoi commence, tableau final pas encore connu
        reste = list(x.index)
        for rang, k in plan:
            mt.loc[reste[-k:], "tour"] = rang
            reste = reste[:-k]
    mt = mt.drop(index=hors)
    mt["code"] = mt.competition
    mt["competition"] = mt.competition.map(noms)
    return fx, mt.reset_index(drop=True)

def _clubelo_api(brut, an):
    """Telecharge et met en cache le classement ClubElo au 1er aout de l'annee `an`."""
    f = brut / f"clubelo_{an}.csv"
    if not f.exists():
        req = urllib.request.Request(f"http://api.clubelo.com/{an}-08-01", headers={"User-Agent": "the_best/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                f.write_bytes(r.read())
        except OSError:
            return {}
    try:
        df = pd.read_csv(f)
        return dict(zip(df["Club"].astype(str), pd.to_numeric(df["Elo"], errors="coerce")))
    except Exception:
        return {}

# ---------- niveau des clubs et des selections ----------
def elo_clubs(brut, fx):
    """Chaque club repart de sa note ClubElo du 1er aout, puis notre calcul prend la suite."""
    hors = r"Qualifiers|Nations|Friendlies|Euro|World_Cup|Asian_Cup|AFCON|Copa_America|Gold_Cup|WSL"
    cx = fx[(~fx.competition.str.contains(hors) | fx.competition.eq("Club_World_Cup")) & (fx.date >= "2005-07-01")].copy()
    ce = pd.read_csv(telecharge(brut, "EloRatings.csv", CLUBELO), parse_dates=["date"])
    hist = pd.read_csv(telecharge(brut, "Matches.csv", CLUBELO), usecols=["MatchDate", "HomeTeam", "AwayTeam", "FTHome", "FTAway"], parse_dates=["MatchDate"])
    j = cx.merge(hist, left_on=["date", "home_score", "away_score"], right_on=["MatchDate", "FTHome", "FTAway"])
    v = pd.concat([j[["home_team_id", "HomeTeam"]].set_axis(["i", "n"], axis=1), j[["away_team_id", "AwayTeam"]].set_axis(["i", "n"], axis=1)]).value_counts().reset_index(name="c")
    v = v.drop_duplicates("i").drop_duplicates("n")
    connus = set(ce.club)
    lien = {i: n for i, n, c in zip(v.i, v.n, v.c) if c >= 15 and n in connus}
    nom = pd.concat([cx[["home_team_id", "home_team"]].set_axis(["i", "n"], axis=1), cx[["away_team_id", "away_team"]].set_axis(["i", "n"], axis=1)]).drop_duplicates("i", keep="last").set_index("i").n.to_dict()
    court = lambda t: " ".join(w for w in norm(t).split() if w not in ("fc", "cf", "sc", "ac", "fk", "sk", "sv", "kv", "as", "afc"))
    par_nom, pris = {court(c): c for c in connus}, set(lien.values())
    for i, n in nom.items():
        if i not in lien and par_nom.get(court(n)) not in pris | {None}:
            lien[i] = par_nom[court(n)]
            pris.add(lien[i])
    notes = {c: (q.date.to_numpy(), q.elo.to_numpy()) for c, q in ce.sort_values("date").groupby("club")}
    def note(i, d):
        a, b = notes[lien[i]]
        k = np.searchsorted(a, np.datetime64(d), "left") - 1
        return b[k] if k >= 0 and (np.datetime64(d) - a[k]) / np.timedelta64(1, "D") < 120 else np.nan
    E, out, annee, base = {}, [], None, 1500.0
    for d, h, a, bh, ba in zip(cx.date, cx.home_team_id, cx.away_team_id, cx.home_score, cx.away_score):
        an = d.year - (d.month < 8)
        if an != annee:
            annee = an
            c = {i: note(i, pd.Timestamp(an, 8, 2)) for i in lien}
            c = {i: e for i, e in c.items() if e == e}
            if not c and an >= 2025:
                api = _clubelo_api(brut, an)
                c = {i: api[n] for i, n in lien.items() if n in api and api[n] == api[n]}
            com = [i for i in c if i in E]
            if len(com) > 50:
                p = np.polyfit([E[i] for i in com], [c[i] for i in com], 1)
                E = {i: p[0] * e + p[1] for i, e in E.items()}
            E.update(c)
            base = float(np.quantile(list(c.values()), 0.1)) if c else base
        eh, ea = E.get(h, base), E.get(a, base)
        out.append((eh, ea))
        if bh == bh and ba == ba:
            g = bh - ba
            n = abs(g)
            v = 20 * (1 if n < 2 else 1.5 if n == 2 else (11 + n) / 8) * ((g > 0) + 0.5 * (g == 0) - 1 / (1 + 10 ** ((ea - eh - 65) / 400)))
            E[h], E[a] = eh + v, ea - v
    cx["Eh"], cx["Ea"] = np.array(out).T
    return cx.set_index("match_id")[["Eh", "Ea"]]

MAJEURS = ["FIFA World Cup", "UEFA Euro", "African Cup of Nations", "Copa América", "AFC Asian Cup", "Gold Cup"]
ALIAS = {"usa": "united states", "korea republic": "south korea", "ir iran": "iran", "cote d ivoire": "ivory coast", "turkiye": "turkey", "czechia": "czech republic",
         "congo dr": "dr congo", "cabo verde": "cape verde", "cape verde islands": "cape verde", "bosnia herzegovina": "bosnia and herzegovina", "china pr": "china", "ireland": "republic of ireland"}
def elo_selections(brut, x):
    if x.empty:
        return np.empty((0, 2))
    res = pd.read_csv(telecharge(brut, "selections_results.csv", SELECTIONS), parse_dates=["date"]).dropna(subset=["home_score", "away_score"])
    poids = lambda t: 60 if t == "FIFA World Cup" else 50 if t in MAJEURS else 40 if "qualification" in t or "Nations League" in t else 20 if t == "Friendly" else 30
    pays = lambda t: ALIAS.get(norm(t), norm(t))
    E, jour = {}, {}
    for m in res.sort_values("date").itertuples(index=False):
        eh, ea = E.get(m.home_team, 1500.0), E.get(m.away_team, 1500.0)
        d, att = m.home_score - m.away_score, 1 / (1 + 10 ** (-(eh - ea + (0 if str(m.neutral).upper() == "TRUE" else 100)) / 400))
        n = abs(d)
        delta = poids(m.tournament) * (1 if n <= 1 else 1.5 if n == 2 else (11 + n) / 8) * ((d > 0) + 0.5 * (d == 0) - att)
        jour.setdefault(m.date, []).append((pays(m.home_team), pays(m.away_team), eh, ea))
        E[m.home_team], E[m.away_team] = eh + delta, ea - delta
    def cherche(date, h, a):
        for besoin in (2, 1):
            for dj in (0, -1, 1):
                for x_, y_, eh, ea in jour.get(date + pd.Timedelta(days=dj), ()):
                    if (x_ == h) + (y_ == a) >= besoin:
                        return eh, ea
                    if (x_ == a) + (y_ == h) >= besoin:
                        return ea, eh
        return np.nan, np.nan
    return np.array([cherche(d, pays(h), pays(a)) for d, h, a in zip(x.date, x.home_team, x.away_team)])

# ---------- enjeu : memes simulations que la v1 ----------
def issues(l1, l2):
    k = np.arange(11)
    p, q = poisson.pmf(k, np.atleast_1d(l1)[:, None]), poisson.pmf(k, np.atleast_1d(l2)[:, None])
    J = p[:, :, None] * q[:, None, :]
    return np.tril(np.ones((11, 11)), -1).ravel() @ J.reshape(len(J), -1).T, np.einsum("ijj->i", J)

def enjeux_championnat(x, lam, rng, N=2000):
    """Ce que chaque match change aux chances de titre (et de top 4, pour un quart). Les matchs a venir sont simules aussi."""
    x = x.drop_duplicates(["home_team_id", "away_team_id"]).assign(futur=x.home_score.isna()).sort_values(["futur", "date", "match_id"])
    ids = sorted(set(x.home_team_id) | set(x.away_team_id))
    pos = {i: k for k, i in enumerate(ids)}
    H, A = x.home_team_id.map(pos).to_numpy(), x.away_team_id.map(pos).to_numpy()
    eh, ea = x.Eh_brut.to_numpy(float), x.Ea_brut.to_numpy(float)
    gh, ga = x.home_score.to_numpy(float), x.away_score.to_numpy(float)
    n, pts, gd, elo = len(ids), np.zeros(len(ids)), np.zeros(len(ids)), np.full(len(ids), np.nan)
    for h, a, u, v in zip(H[::-1], A[::-1], eh[::-1], ea[::-1]):
        elo[h], elo[a] = u, v
    res, i = {}, 0
    joues = int(x.home_score.notna().sum())                  # les matchs a venir sont a la fin
    while i < joues:
        vus, j = set(), i
        while j < joues and H[j] not in vus and A[j] not in vus:
            vus |= {H[j], A[j]}
            j += 1
        elo[H[i:j]], elo[A[i:j]] = eh[i:j], ea[i:j]
        r = np.arange(i, len(x))
        pv, pn = issues(lam("club", elo[H[r]], elo[A[r]], 1.0), lam("club", elo[A[r]], elo[H[r]], -1.0))
        U = rng.random((N, len(r)), dtype=np.float32)
        V, D = U < pv, (U >= pv) & (U < pv + pn)
        Ih, Ia = np.eye(n, dtype=np.float32)[H[r]], np.eye(n, dtype=np.float32)[A[r]]
        total = pts + 0.001 * gd + (3 * V + D).astype(np.float32) @ Ih + (3 * (~V & ~D) + D).astype(np.float32) @ Ia
        total = total + rng.random((N, n), dtype=np.float32) * 0.01
        tri = np.sort(total, axis=1)
        util_t = (total >= tri[:, [-1]]).astype(np.float32)
        util_4 = (total >= tri[:, [-min(4, n)]]).astype(np.float32)
        for k in range(i, j):
            v, d = V[:, k - i], ~V[:, k - i] & ~D[:, k - i]
            for t, g, p in ((H[k], v, d), (A[k], d, v)):
                et = max(float(util_t[g, t].mean() - util_t[p, t].mean()), 0.0) if g.any() and p.any() else 0.0
                e4 = 0.25 * max(float(util_4[g, t].mean() - util_4[p, t].mean()), 0.0) if g.any() and p.any() else 0.0
                res[(x.match_id.iloc[k], ids[t])] = (et, e4)
        for k in range(i, j):
            s = np.sign(gh[k] - ga[k])
            pts[H[k]] += {1: 3, 0: 1}.get(s, 0)
            pts[A[k]] += {-1: 3, 0: 1}.get(s, 0)
            gd[H[k]] += gh[k] - ga[k]
            gd[A[k]] -= gh[k] - ga[k]
        i = j
    return res

def difficulte(M, lam, haut, rng):
    """A quel point une equipe du niveau des 8 meilleures aurait du mal a gagner chaque titre (et le top 4 en ligue)."""
    Q = pd.concat([M[["type", "saison", "competition", "home_team_id", "Eh"]].set_axis(["type", "saison", "competition", "i", "e"], axis=1),
                   M[["type", "saison", "competition", "away_team_id", "Ea"]].set_axis(["type", "saison", "competition", "i", "e"], axis=1)]).dropna(subset=["e"])
    def passe(g, ref, adv, manches):
        a, b = rng.poisson(lam(g, ref, adv) * manches, 4000), rng.poisson(lam(g, adv, ref) * manches, 4000)
        return (a > b).mean() + 0.5 * (a == b).mean()
    val = {}
    for (g, s), x in Q.groupby(["type", "saison"]):
        ref = x.groupby("i").e.mean().nlargest(8).mean()
        for cp, y in x.groupby("competition"):
            E = y.groupby("i").e.mean().sort_values(ascending=False).to_numpy()
            if cp in LIGUES:
                E = np.delete(E, len(E) // 2)
                k = len(E)
                pv, pn = issues(np.r_[lam(g, ref, E, 1.0), lam(g, ref, E, -1.0)], np.r_[lam(g, E, ref, -1.0), lam(g, E, ref, 1.0)])
                u = rng.random((4000, len(pv)))
                moi = (3 * (u < pv) + ((u >= pv) & (u < pv + pn))).sum(1)
                P = np.zeros((4000, k))
                for i in range(k):
                    for j in range(k):
                        if i != j:
                            a, b = issues(lam(g, E[i], E[j], 1.0), lam(g, E[j], E[i], -1.0))
                            w = rng.random(4000)
                            P[:, i] += 3 * (w < a) + ((w >= a) & (w < a + b))
                            P[:, j] += 3 * (w >= a + b) + ((w >= a) & (w < a + b))
                perdu, nul = 3 * (u >= pv + pn), (u >= pv) & (u < pv + pn)
                P += (perdu + nul)[:, :k] + (perdu + nul)[:, k:]
                P_tri = np.sort(P, axis=1)
                p = (moi > P_tri[:, -1]).mean() + 0.5 * (moi == P_tri[:, -1]).mean()
                p4 = (moi > P_tri[:, -min(3, k)]).mean() + 0.5 * (moi == P_tri[:, -min(3, k)]).mean()
                val[(cp, s)] = (-np.log(np.clip(p, 0.002, 0.98)) / haut, -np.log(np.clip(p4, 0.002, 0.98)) / haut)
            else:
                p = 1.0
                for taille in ((32, 16, 8, 4, 2) if len(E) > 32 and g == "selection" else (16, 8, 4, 2)):
                    p *= np.mean([passe(g, ref, e, 2 if g == "club" and taille > 2 else 1) for e in E[:taille]])
                v = -np.log(np.clip(p, 0.002, 0.98)) / haut
                val[(cp, s)] = (v, v)
    return val

# ---------- joueurs, tirs, postes ----------
OUTILS = ["accurateFwdZonePass", "accurateBackZonePass", "finalThirdEntries", "totalAttAssist", "bigChanceCreated",
          "penaltyConceded", "ownGoals", "errorLeadToGoal", "errorLeadToShot", "clearanceOffLine", "sixYardBlock", "lastManTackle", "blockedScoringAtt",
          "possWonAtt3rd", "possWonMid3rd", "possWonDef3rd", "progressiveCarries", "possLostCtrl",
          "saves", "savedIbox", "savedObox", "bigChanceSaves", "penaltyFaced", "penaltySave", "penGoalsConceded", "goalsConceded", "ownGoalsConceded",
          "goodHighClaim", "totalHighClaim", "crossNotClaimed", "accurateKeeperSweeper", "totalKeeperSweeper", "gkSmother", "accurateKeeperThrows", "accurateLaunches"]
ACTIONS = {"tacles": "wonTackle", "interceptions": "interception", "recuperations": "ballRecovery", "tacles_tentes": "totalTackle", "dribbles_subis": "challengeLost", "aeriens_gagnes": "aerialWon",
           "aeriens_perdus": "aerialLost", "passes": "totalPass", "passes_reussies": "accuratePass", "passes_avant": "accurateFwdZonePass", "entrees_dernier_tiers": "finalThirdEntries",
           "relances_longues": "longPassOwnToOppSuccess", "passes_cles": "totalAttAssist", "entrees_surface": "penAreaEntries", "touches": "touches", "controles_rates": "unsuccessfulTouch", "ballons_perdus": "dispossessed"}
def poste_match(jm):
    """Poste occupe dans chaque match ; vide pour un remplacant."""
    p, cote, trois = jm.position, jm.position_side.isin(["Left", "Right"]), jm.team_formation.astype(str).str[0].isin(["3", "5"])
    pointes = jm.assign(a=p.eq("Striker")).groupby(["match_id", "team_id"]).a.transform("sum")
    ailier3 = (p == "Striker") & jm.position_side.isin(["Left/Centre", "Centre/Right"]) & (pointes >= 3)
    g = jm.position_side.isin(["Left", "Left/Centre"])
    lateral, large, ailier = cote & (p.isin(["Defender", "Wing Back"]) | ((p == "Midfielder") & trois)), cote & (p == "Midfielder") & ~trois, ailier3 | (cote & p.isin(["Attacking Midfielder", "Striker"]))
    return np.select([p == "Goalkeeper", (p == "Defender") & ~cote, lateral & g, lateral, p == "Defensive Midfielder", (p == "Midfielder") & ~cote, large & g, large, ailier & g, ailier, p == "Attacking Midfielder", p == "Striker"],
                           ["Goalkeeper", "Centre-Back", "Left-Back", "Right-Back", "Defensive Midfield", "Central Midfield", "Left Midfield", "Right Midfield", "Left Winger", "Right Winger", "Attacking Midfield", "Centre-Forward"], default="")

def joueurs(brut, mt, s):
    """Une ligne par joueur et par match joue de la saison s."""
    import complements
    joue = mt[(mt.saison == s) & mt.home_score.notna()].set_index("match_id")
    ident = ["match_id", "player_id", "player_name", "first_name", "last_name", "team_id", "team_name", "position", "position_side", "team_formation", "shirt_number", "minsPlayed", "gameStarted", "goals", "goalAssist", "penaltyWon", "competition", "season"]
    jm = complements.feuilles(brut, joue.index, [*ident, *dict.fromkeys([*OUTILS, *ACTIONS.values()])])
    jm = complements.fa_cup(jm, joue.index)
    jm = jm.rename(columns={"minsPlayed": "minutes", "goals": "buts", "goalAssist": "passes_d", "competition": "code"})
    for k in ("saison", "competition", "type", "date", "tour"):
        jm[k] = jm.match_id.map(joue[k])
    chiffres = ["buts", "passes_d", "penaltyWon", *dict.fromkeys([*OUTILS, *ACTIONS.values()])]
    jm[chiffres] = jm[chiffres].astype(float).fillna(0)
    jm = complements.passes(jm)
    jm = complements.postes(brut, jm)
    jm["domicile"] = jm.team_id == jm.match_id.map(joue.home_team_id)
    v = tirs(brut, list(joue.index))
    jm["tirs_xg"] = jm.match_id.isin(v[v.xg > 0].match_id)
    v = v[~v.csc].assign(np=lambda d: d.xg.where(~d.pen, 0.0), pm=lambda d: d.pen & d.is_goal).groupby(["match_id", "player_id"]).agg(npxg=("np", "sum"), pen_tentes=("pen", "sum"), penaltys=("pm", "sum"))
    jm = jm.join(v, on=["match_id", "player_id"]).fillna({"npxg": 0, "pen_tentes": 0, "penaltys": 0})
    jm["npxg"] *= R["echelle_xg"]
    xm_match = pq.read_table(
        telecharge(brut, "opta_xmetrics_bymatch.parquet", OPTA),
        columns=["match_id", "player_id", "team_id", "xa", "chain_xg", "xpass_overperformance", "gsaa", "xgot_faced", "goals_conceded", "gsaa_minutes", "containment_woe", "tackle_poss_woe", "aerial_poss_woe"],
        filters=[("match_id", "in", list(joue.index))],
    ).to_pandas()
    xm_match = complements.identifiants(xm_match).drop_duplicates(["match_id", "team_id", "player_id"], keep="last")
    jm = jm.merge(xm_match.rename(columns={"xa": "xa_match"}), on=["match_id", "team_id", "player_id"], how="left")
    xm = pd.read_parquet(telecharge(brut, "opta_xmetrics.parquet", OPTA), columns=["player_id", "team_id", "competition", "season", "xa"]).groupby(["competition", "season", "team_id", "player_id"]).xa.sum()
    cle = ["code", "season", "team_id", "player_id"]
    connues = set(xm.index.droplevel(["team_id", "player_id"]))
    jm, xa, jm["actions"] = complements.totaux(brut, jm, set(zip(jm.code, jm.season)) - connues)      # actions : passes du match connues
    cles = jm.totalAttAssist + 2 * jm.bigChanceCreated + 1e-3 * jm.minutes / 90
    jm["xa"] = jm.join(xm.rename("xa_s"), on=cle).xa_s.fillna(0).to_numpy() * cles / cles.groupby([jm[k] for k in cle]).transform("sum") * R["echelle_xa"]
    sans = np.array([k not in connues for k in zip(jm.code, jm.season)], dtype=bool)
    jm.loc[sans, "xa"] = cles[sans] * jm.xa[~sans].sum() / max(cles[~sans].sum(), 1) if (~sans).any() else 0.0      # sans les evenements du match : valeur moyenne d'une passe cle
    jm["xa"] = (xa * R["echelle_xa"]).fillna(jm.xa)          # xA absente de la source : recalculee match par match
    jm["xa"] = (jm["xa_match"] * R["echelle_xa"]).fillna(jm.xa)      # priorite a la xA exacte par match (opta_xmetrics_bymatch)
    jm = jm.drop(columns=["xa_match"])
    # poste le plus joue (hors matchs « hors score »)
    jm["sp_m"] = poste_match(jm)
    jm_sp = jm[~jm.competition.isin(SELECTIONS_SUPP.values())]
    q = jm_sp[jm_sp.sp_m != ""].groupby(["player_id", "sp_m"]).minutes.sum().reset_index().sort_values("minutes").drop_duplicates("player_id", keep="last").set_index("player_id").sp_m
    seuls = set(jm_sp.player_id[jm_sp.gameStarted.eq(1)]) - set(q.index)
    if seuls and s < 2017:
        v = complements.voisins(brut, seuls, s).assign(team_id="", team_formation="")
        v = v.assign(sp_m=poste_match(v))
        v = v[v.sp_m != ""].groupby(["player_id", "proche", "sp_m"]).size().reset_index(name="n").sort_values(["proche", "n"], ascending=[True, False]).drop_duplicates("player_id")
        q = pd.concat([q, v.set_index("player_id").sp_m])
    jm["sp"] = jm.player_id.map(q).fillna("inconnu")
    jm["poste"] = jm.sp.map(GRAND)
    return jm

def tirs(brut, ids):
    cols = ["match_id", "player_id", "team_id", "minute", "is_goal", "situation", "xg", "xgot", "is_own_goal"]
    if not ids:
        return pd.DataFrame(columns=[*cols, "csc", "pen"])
    t = pq.read_table(telecharge(brut, "opta_shot_events.parquet", OPTA), columns=cols, filters=[("match_id", "in", ids)]).to_pandas()
    import complements
    import historique_2008
    t = complements.identifiants(t)
    eh = historique_2008.tirs(brut, ids)
    if not eh.empty:
        t = pd.concat([t, eh], ignore_index=True)
    t["csc"], t["pen"], t["xg"] = t.is_own_goal.fillna(False).astype(bool), t.situation.eq("Penalty"), t.xg.fillna(0)
    return t[~(t.pen & (t.minute >= 120))].reset_index(drop=True)      # une seance de tirs au but n'est pas du jeu

def contexte(mt, jm, s, rng):
    """Buts attendus de chaque equipe et enjeu de chaque match (enjeu nul si rng est absent)."""
    M = mt[mt.saison == s]
    d = pd.DataFrame(index=jm.index)
    i = M.set_index("match_id")
    a, b = jm.match_id.map(i.Eh_c), jm.match_id.map(i.Ea_c)
    d["Eq"], d["Ea"], sel = np.where(jm.domicile, a, b), np.where(jm.domicile, b, a), jm.type.eq("selection")
    dom = np.where(sel, 0.0, np.where(jm.domicile, 1.0, -1.0))
    for g, q in (("club", ~sel), ("selection", sel)):
        if q.any():
            ref = d.Eq[q & (jm.competition.isin(CINQ) | sel)].mean()     # equipe moyenne des cinq grands championnats, pour tous
            d.loc[q, "lam_eq"], d.loc[q, "lam_adv"] = lam(g, d.Eq[q], d.Ea[q], dom[q]), lam(g, d.Ea[q], d.Eq[q], -dom[q])
            d.loc[q, "lam_ref"], d.loc[q, "lam_adv_ref"] = lam(g, ref, d.Ea[q], dom[q]), lam(g, d.Ea[q], ref, -dom[q])
    if rng is None:
        return d.assign(enjeu=0.0)
    enjeu = {}
    for _, x in M[M.competition.isin(LIGUES)].groupby("competition"):
        enjeu.update(enjeux_championnat(x, lam, rng))
    val = difficulte(M[~M.competition.isin(AJOUTS.values())].assign(Eh=M.Eh_c, Ea=M.Ea_c), lam, R["difficulte_maximale"], rng)
    d["enjeu"] = [enjeu.get((a, b), (0.0, 0.0))[0] * val[(c, s)][0] + enjeu.get((a, b), (0.0, 0.0))[1] * val[(c, s)][1] if c in LIGUES else 0.0 for a, b, c in zip(jm.match_id, jm.team_id, jm.competition)]
    return d

# ---------- M1 : l'equipe avec et sans le joueur ----------
def segments(brut, mt, s, xg_partout=False):
    M = mt[mt.home_score.notna() & ~mt.competition.isin(SELECTIONS_SUPP.values())].copy()
    ids = list(M.match_id)
    import complements
    st = complements.feuilles(brut, ids, [])
    xi = {k: set(v) for k, v in st[st.gameStarted.eq(1)].groupby(["match_id", "team_id"]).player_id}
    fins = st.groupby("match_id").minsPlayed.max()
    ev = complements.changements(brut, ids)
    t_vide = tirs(brut, [])
    par_ev, par_tir, seg = {k: v for k, v in ev.sort_values("minute").groupby("match_id")}, {k: v for k, v in tirs(brut, ids).groupby("match_id")}, []
    for m in M.itertuples(index=False):
        H, A, G = m.home_team_id, m.away_team_id, m.match_id
        if len(xi.get((G, H), ())) != 11 or len(xi.get((G, A), ())) != 11 or (G not in par_tir and not (str(G).startswith("espn_") and m.home_score == 0 and m.away_score == 0)):
            continue
        terrain, fin, x = {H: set(xi[(G, H)]), A: set(xi[(G, A)])}, 120 if fins[G] > 90 else 90, par_tir.get(G, t_vide)
        e = par_ev.get(G, ev.iloc[:0])
        em, sm = np.minimum(e.minute.to_numpy() + 1, fin), np.minimum(x.minute.to_numpy() + 1, fin)
        chez, but = (x.team_id == H).to_numpy(), x.is_goal.to_numpy(bool)
        cote = np.where(x.csc, ~chez, chez)
        if ((but & cote).sum(), (but & ~cote).sum()) != (m.home_score, m.away_score):
            cote = chez
        np_xg = np.where(x.pen | x.csc, 0.0, x.xg) * R["echelle_xg"]
        bornes = sorted({0, fin} | {int(v) for v in em if 0 < v < fin})
        for a, z in zip(bornes, bornes[1:]):
            for r in e[em == a].itertuples(index=False):
                if a > 0 and r.team_id in terrain:
                    if r.event_type == "substitution":
                        terrain[r.team_id].discard(r.player_off_id)
                        if isinstance(r.player_on_id, str) and r.player_on_id:
                            terrain[r.team_id].add(r.player_on_id)
                    else:
                        terrain[r.team_id].discard(r.player_id)
            k, av = (sm > a) & (sm <= z), (sm <= a) & but
            seg.append((m.saison, xg_partout or m.competition in LIGUES, m.Eh_c, m.Ea_c, z - a, sorted(terrain[H]), sorted(terrain[A]), (k & but & cote).sum(), (k & but & ~cote).sum(),
                        (av & cote).sum() - (av & ~cote).sum(), len(terrain[H]) - len(terrain[A]), np_xg[k & chez].sum(), np_xg[k & ~chez].sum()))
    seg = pd.DataFrame(seg, columns=["saison", "axg", "elo_h", "elo_a", "duree", "H", "A", "buts_h", "buts_a", "ecart_avant", "avantage_num", "xg_h", "xg_a"])
    return seg[seg.duree > 0]

def lignes(d):
    noms = sorted({p for l in d.H for p in l} | {p for l in d.A for p in l})
    pos = {p: i for i, p in enumerate(noms)}
    K, n = len(noms), len(d)
    nh, na = d.H.str.len().to_numpy(), d.A.str.len().to_numpy()
    ih, ia = np.fromiter((pos[p] for l in d.H for p in l), int, nh.sum()), np.fromiter((pos[p] for l in d.A for p in l), int, na.sum())
    rh, ra = np.repeat(np.arange(n), nh), np.repeat(np.arange(n), na)
    ecart, num = d.ecart_avant.clip(-2, 2).to_numpy(), d.avantage_num.to_numpy(float)
    def ctrl(sens):
        x = ecart * sens
        return np.column_stack([np.ones(n), np.full(n, 0.5 * sens), x == -2, x == -1, x == 1, x == 2, num * sens]).astype(float)
    C = sparse.csr_matrix(np.vstack([ctrl(1), ctrl(-1)]))
    X = sparse.csr_matrix((np.r_[np.ones(len(ih)), -np.ones(len(ia)), np.ones(len(ia)), -np.ones(len(ih))], (np.r_[rh, ra, ra + n, rh + n], np.r_[ih, ia + K, ia, ih + K])), shape=(2 * n, 2 * K))
    axg, f, du = d.axg.to_numpy(), 90 / d.duree.to_numpy(float), d.duree.to_numpy(float)
    y = np.r_[np.where(axg, 0.5 * d.buts_h + 0.5 * d.xg_h, d.buts_h) * f, np.where(axg, 0.5 * d.buts_a + 0.5 * d.xg_a, d.buts_a) * f]
    w = np.tile(du / 90 * np.where(axg, 1.0, 0.5), 2)
    mn = np.bincount(np.r_[ih, ia], np.r_[du[rh], du[ra]], K)
    el = np.bincount(np.r_[ih, ia], np.r_[(du * d.elo_h)[rh], (du * d.elo_a)[ra]], K) / np.maximum(mn, 1)
    return sparse.hstack([X, C]).tocsr(), y, w, noms, mn, el

def ridge(d, pente, prior=None, inverse=False, poids_t=None):
    X, y, w, noms, mn, el = lignes(d)
    if poids_t is not None:
        w = w * np.tile(poids_t, 2)
    K = len(noms)
    b0 = pente * (el - np.average(el, weights=np.maximum(mn, 1))) / 11
    b0 = np.r_[b0, b0]
    for i, p in enumerate(noms):
        if prior and p in prior:
            b0[i], b0[i + K] = prior[p]
    b0 = np.r_[b0, np.zeros(N_CTRL)]
    XW = X.multiply(w[:, None]).tocsr()
    M = (XW.T @ X).toarray()
    M[np.diag_indices_from(M)] += np.r_[np.full(K, float(REG)), np.full(K, float(REG_DEF)), np.full(N_CTRL, 1e-3)]
    F = cho_factor(M, lower=True, overwrite_a=True, check_finite=False)
    b = b0 + cho_solve(F, XW.T @ (y - X @ b0), check_finite=False)
    out = {"b": b, "b0": b0, "noms": noms, "K": K, "mn": mn}
    if inverse:
        out["S"] = cho_solve(F, np.eye(2 * K + N_CTRL), overwrite_b=True, check_finite=False)
        out["sigma2"] = float((w * (y - X @ b) ** 2).sum() / len(y))
    return out

def impact(seg, s, mini):
    """Impact de chaque joueur pendant la saison s, une fois retire son propre passe."""
    av, prior = seg[seg.saison < s].reset_index(drop=True), None
    if len(av):                                              # 2011/12 n'a pas de passe : depart au niveau de l'equipe
        m = ridge(av, PENTE, poids_t=0.6 ** (s - 1 - av.saison.to_numpy()))
        prior = {p: (m["b"][k], m["b"][k + m["K"]]) for k, p in enumerate(m["noms"])}
    m = ridge(seg[seg.saison == s].reset_index(drop=True), PENTE, prior, inverse=True)
    K, S, b, b0, k = m["K"], m["S"], m["b"], m["b0"], np.arange(m["K"])
    x = pd.DataFrame({"att": b[k] - S[k, k] * (REG * b0[k]) - S[k, k + K] * (REG_DEF * b0[k + K]),
                      "def": b[k + K] - S[k + K, k] * (REG * b0[k]) - S[k + K, k + K] * (REG_DEF * b0[k + K]), "mn": m["mn"]}, index=m["noms"])
    x["net"] = x.att + x["def"]
    g = np.flatnonzero(m["mn"] >= mini)
    C = m["sigma2"] * (S[np.ix_(g, g)] + S[np.ix_(g + K, g + K)] + S[np.ix_(g, g + K)] + S[np.ix_(g + K, g)])
    return x, [m["noms"][q] for q in g], C

# ---------- score ----------
def melange(jm):
    """Part du temps passe a chaque poste, une colonne par poste (postes de moins de 5 % ignores)."""
    t = jm[jm.sp_m != ""].groupby(["player_id", "sp_m"]).minutes.sum().unstack(fill_value=0.0)
    t = t.div(t.sum(axis=1), axis=0)
    t = t.where(t >= 0.05, 0.0)
    t = t.div(t.sum(axis=1), axis=0).reindex(jm.player_id).reset_index(drop=True)
    vide = t.isna().all(axis=1)
    t = t.fillna(0.0)
    t["inconnu"] = vide.astype(float)
    return t.set_index(jm.index)

def creation(p, x, w, a_passes, a_xa):
    """Passes decisives et xA melangees ; une mesure absente de la source ne compte ni pour ni contre le joueur."""
    return np.select([a_passes & a_xa, a_passes, a_xa], [(1 - w) * p + w * x, p, x], 0.0)

def apport_match(d):
    """Apport de chaque match aux reglages centraux, sans poids de match : finition, creation, construction et penaltys."""
    att = lambda a: np.exp(0.5 * d[f"p_{a}_eq"] + 0.5 * d[f"p_{a}_ref"])
    F = np.where(d.a_xg, 0.5 * (d.npg - att("buts")) + 0.5 * (d.npxg - att("xg")), d.npg - att("buts"))
    A = creation(d.passes_d - att("passes"), d.xa - att("xa"), 0.5, d.a_passes, d.a_actions)
    return pd.DataFrame({"finition": F, "creation": A, "construction": np.where(d.a_actions, 0.25 * (d.constr - att("constr")), 0.0),
                         "penaltys": 0.5 * d.pen_net}, index=d.index).mul(d.competition.map(FACTEUR).fillna(1.0), axis=0)

def prepare(jm, ctx, s, options):
    """Attendus de chaque joueur dans chaque match et colonnes du score."""
    MOD = {k: lgb.Booster(model_str=(MODELES / f"m2_{k}.txt").read_text(encoding="utf-8").replace("\r\n", "\n")) for k in ("buts", "xg", "passes", "xa", "constr")}
    cats = MOD["buts"].pandas_categorical[0]
    parts = sum(t * (jm[f] / jm.groupby(["match_id", "team_id"])[f].transform("sum").clip(lower=1)) for f, t in R["construction"].items())
    d = jm.assign(constr=parts * jm.sp.map(R["construction_poste"]).fillna(1) * ctx.lam_eq, enjeu=ctx.enjeu)
    base = np.log(jm.minutes.clip(1, 130) / 90).to_numpy()
    for r, (a, b) in {"eq": ("lam_eq", "lam_adv"), "ref": ("lam_ref", "lam_adv_ref")}.items():
        X = pd.DataFrame({"sp": pd.Categorical(jm.sp.where(jm.sp.isin(cats), "inconnu"), categories=cats), "minutes": jm.minutes, "lam": ctx[a], "lam_a": ctx[b], "titu": jm.gameStarted.fillna(0).astype(int), "est_sel": jm.type.eq("selection").astype(int)})
        if options["postes_melanges"]:                       # sous-poste reel sp_m pour les titulaires ; melange saisonnier pour les remplacants
            parts_p = melange(jm)
            sp_connu = jm.sp_m.isin(cats).to_numpy()
            for k, m in MOD.items():
                e = np.zeros(len(jm))
                if sp_connu.any():
                    e[sp_connu] = np.exp(m.predict(X[sp_connu].assign(sp=pd.Categorical(jm.sp_m[sp_connu], categories=cats)), raw_score=True))
                if (~sp_connu).any():
                    for poste in parts_p:
                        w = parts_p[poste].to_numpy()
                        q = (~sp_connu) & (w > 0)
                        if q.any():
                            e[q] += w[q] * np.exp(m.predict(X[q].assign(sp=pd.Categorical([poste if poste in cats else "inconnu"] * int(q.sum()), categories=cats)), raw_score=True))
                d[f"p_{k}_{r}"] = np.log(np.maximum(e, 1e-9)) + base
            continue
        for k, m in MOD.items():
            d[f"p_{k}_{r}"] = m.predict(X, raw_score=True) + base
    d["poids_tour"] = [1.0 if c in LIGUES else POIDS_TOUR[genre(c)][t] for c, t in zip(d.competition, d.tour)]
    d["a_xg"] = d.competition.isin(LIGUES) | np.array([(c, s) in XG_TOURNOIS for c in d.competition])
    if options["xg_partout"]:
        d["a_xg"] = d.tirs_xg
    d["a_actions"] = d.a_xg & (d.actions if options["xg_partout"] else True)      # xA et construction : seulement si les passes du match sont connues
    b = d.groupby("competition")[["buts", "passes_d"]].transform("sum")      # Coupe de France, coupes et Portugal d'avant 2015 : la source ne donne presque aucune passe decisive
    d["a_passes"] = (b.passes_d >= 0.3 * b.buts) | (b.buts < 15) | (not options["xg_partout"])
    d["npg"], d["pen_net"] = (d.buts - d.penaltys).clip(lower=0), d.penaltys - (d.pen_tentes - d.penaltys).clip(lower=0)
    if options["sans_biais"]:                                # l'attendu de chaque competition est ramene a ce qui s'y marque vraiment cette saison
        champ = d[d.poste.ne("Goalkeeper")]
        for k, reel in {"buts": "npg", "xg": "npxg", "passes": "passes_d", "xa": "xa", "constr": "constr"}.items():
            z = champ if k in ("buts", "passes") else champ[champ.a_xg if k == "xg" else champ.a_actions]
            q = pd.DataFrame({"r": z[reel].fillna(0), "e": np.exp(z[f"p_{k}_eq"])}).groupby([z.competition, z.player_id]).sum()
            tous_ = q.groupby(level=0).sum()
            lui = q.reindex(pd.MultiIndex.from_frame(d[["competition", "player_id"]])).fillna(0.0).to_numpy()      # sans le joueur evalue (plan, V3.1-C)
            tot = tous_.reindex(d.competition).fillna(0.0).to_numpy()
            f = np.log((tot[:, 0] - lui[:, 0] + 50) / (tot[:, 1] - lui[:, 1] + 50))
            for r in ("eq", "ref"):
                d[f"p_{k}_{r}"] += f
    if options["penalty_obtenu"]:                            # la moitie d'un penalty (0,76 but) au joueur fauche, moins la moyenne de son poste
        moyen = d.penaltyWon.groupby(d.sp).sum() / d.minutes.groupby(d.sp).sum()
        d["pen_net"] = d.pen_net + 0.76 * (d.penaltyWon - d.sp.map(moyen) * d.minutes)

    # AG-2 : Prevention directe (penaltys concedes, CSC, erreurs menant a un but/tir, sauvetages critiques)
    prev_brut = (
        -0.38 * d.get("penaltyConceded", 0.0)
        - 1.00 * d.get("ownGoals", 0.0)
        - 0.85 * d.get("errorLeadToGoal", 0.0)
        - 0.12 * d.get("errorLeadToShot", 0.0)
        + 0.50 * d.get("clearanceOffLine", 0.0)
        + 0.20 * d.get("lastManTackle", 0.0)
        + 0.15 * d.get("sixYardBlock", 0.0)
    )
    taux_prev = prev_brut.groupby(d.sp).sum() / d.minutes.groupby(d.sp).sum().clip(lower=1.0)
    d["prev_net"] = prev_brut - d.sp.map(taux_prev).fillna(0.0) * d.minutes

    # AG-2 : Controle sous pression & valeur defensive ajustee a la possession adverse
    passes_eq = d.groupby(["match_id", "team_id"]).totalPass.transform("sum").clip(lower=1.0)
    passes_match = d.groupby("match_id").totalPass.transform("sum").clip(lower=2.0)
    part_adv = (2.0 * (passes_match - passes_eq) / passes_match).clip(0.4, 1.8)
    buildup_xg = np.maximum(0.0, d.get("chain_xg", pd.Series(0.0, index=d.index)).fillna(0.0) - d.npxg - d.xa)
    xpass_op = d.get("xpass_overperformance", pd.Series(0.0, index=d.index)).fillna(0.0)
    woe_def = (
        d.get("containment_woe", pd.Series(0.0, index=d.index)).fillna(0.0)
        + d.get("tackle_poss_woe", pd.Series(0.0, index=d.index)).fillna(0.0)
        + 0.5 * d.get("aerial_poss_woe", pd.Series(0.0, index=d.index)).fillna(0.0)
    ) / part_adv
    press_haut = d.get("possWonAtt3rd", pd.Series(0.0, index=d.index)).fillna(0.0) / part_adv
    has_xm = d.get("chain_xg", pd.Series(np.nan, index=d.index)).notna() & d.a_actions
    def_brut = np.where(has_xm, 0.08 * buildup_xg + 0.02 * xpass_op + 0.06 * woe_def + 0.02 * press_haut, 0.0)
    taux_def = pd.Series(def_brut, index=d.index).groupby(d.sp).sum() / d.minutes.groupby(d.sp).sum().clip(lower=1.0)
    d["has_xm"] = has_xm
    d["has_prev"] = d.a_actions
    d["def_net"] = np.where(has_xm, def_brut - d.sp.map(taux_def).fillna(0.0) * d.minutes, 0.0)
    return d, MOD

def merite(jm, ctx, seg, s, avancement, tirages, rng, options=V1, tirs_df=None):
    import gardiens
    mini, mini1 = MINUTES_PLEINES * avancement, MINUTES_M1 * avancement
    x1, noms_c, C = impact(seg, s, mini1)
    jm_sc = jm[~jm.competition.isin(SELECTIONS_SUPP.values())].copy()
    ctx_sc = ctx.loc[jm_sc.index].copy()
    tirs_sc = tirs_df[tirs_df.match_id.isin(set(jm_sc.match_id))].copy() if tirs_df is not None and not tirs_df.empty else tirs_df
    d, MOD = prepare(jm_sc, ctx_sc, s, options)
    gk_raw = gardiens.prepare_gardiens(jm_sc, ctx_sc, tirs_sc, s, FACTEUR, lambda c, t: POIDS_TOUR[genre(c)][t], XG_TOURNOIS, LIGUES)
    t_gk, d_gk, moy_gk = gardiens.score_gardiens(gk_raw, mini, tirages, rng, INTERVALLES, CENTRE, ligues=LIGUES)
    d = d[d.poste.ne("Goalkeeper")].copy()
    tous_champ = d[["match_id", "player_id", "team_id", "date", "competition", "tour", "minutes", "poste"]].assign(apport=apport_match(d).sum(axis=1), avance=d.finalThirdEntries)
    tous_gk = d_gk[["match_id", "player_id", "team_id", "date", "competition", "tour", "minutes", "poste", "apport"]].assign(avance=0.0) if not d_gk.empty else tous_champ.iloc[:0]
    tous = pd.concat([tous_champ, tous_gk], ignore_index=True)
    mn, ml = d.groupby("player_id").minutes.sum(), d[d.competition.isin(LIGUES)].groupby("player_id").minutes.sum()
    dans = set(noms_c)
    connu = set(d.player_id[d.poste.notna()])                # sans poste, pas d'attendu : le joueur n'est pas evalue
    ids = [i for i in mn.index[mn >= mini] if ml.get(i, 0) > 0 and i in dans & connu]
    pos, k = {i: a for a, i in enumerate(ids)}, len(ids)
    d = d[d.player_id.isin(pos)].sort_values("date").reset_index(drop=True)
    code, club, mins, enj, tr, axg, act, psd = d.player_id.map(pos).to_numpy(), d.type.eq("club").to_numpy(), d.minutes.to_numpy(float), d.enjeu.to_numpy(), d.poids_tour.to_numpy() - 1, d.a_xg.to_numpy(), d.a_actions.to_numpy(), d.a_passes.to_numpy()
    npg, npxg, pd_, xa, con, pen, prv, dfn = [d[c].to_numpy(float) for c in ("npg", "npxg", "passes_d", "xa", "constr", "pen_net", "prev_net", "def_net")]
    P = {f"{a}_{b}": d[f"p_{a}_{b}"].to_numpy() for a in MOD for b in ("eq", "ref")}
    fac = d.competition.map(FACTEUR).fillna(1.0).to_numpy()
    def par_match(q, w8):
        att = lambda a: np.exp(q["rho"] * P[f"{a}_eq"] + (1 - q["rho"]) * P[f"{a}_ref"])
        w, h = q["part_xg"], w8 * (1 + q["alpha"] * enj + q["gamma"] * tr)
        F = np.where(axg, (1 - w) * (npg - att("buts")) + w * (npxg - att("xg")), npg - att("buts"))
        A = creation(pd_ - att("passes"), xa - att("xa"), w, psd, act)
        ec = np.clip(np.bincount(code, mins * w8, k) / np.maximum(np.bincount(code, mins * w8 * act, k), 1), 1, 2)
        echel = lambda v: v * fac * h                          # decote symetrique : reduit gains et pertes hors Top 5
        return [echel(F), echel(A), echel(np.where(act, con - att("constr"), 0.0) * q["coef_construction"] * ec[code]), echel(q["coef_penalty"] * pen)]
    vol = lambda q: np.bincount(code, club * mins / 90 * (1 + q["alpha"] * enj + q["gamma"] * tr), k)
    V = par_match(CENTRE, np.ones(len(d)))
    d["apport"] = sum(V)
    T = [np.bincount(code, v, k) for v in V]
    h0 = 1 + CENTRE["alpha"] * enj + CENTRE["gamma"] * tr
    has_prev = d["has_prev"].to_numpy(bool) if "has_prev" in d.columns else act
    has_xm_m = d["has_xm"].to_numpy(bool) if "has_xm" in d.columns else np.zeros(len(d), dtype=bool)
    T_prev = np.where(np.bincount(code, has_prev, k) > 0, np.bincount(code, np.where(has_prev, prv * fac * h0 * CENTRE["coef_prevention"], 0.0), k), np.nan)
    T_def = np.where(np.bincount(code, has_xm_m, k) > 0, np.bincount(code, np.where(has_xm_m, dfn * fac * h0 * CENTRE["coef_def"], 0.0), k), np.nan)
    net, att1, def1 = x1.net[ids].to_numpy(), x1.att[ids].to_numpy(), x1["def"][ids].to_numpy()
    v0 = vol(CENTRE)
    total, b, b_att, b_def = sum(T), net * v0, att1 * v0, def1 * v0
    champ = d[d.competition.isin(LIGUES)].groupby("player_id").competition.last().reindex(ids)
    cinq_m = champ.isin(CINQ).to_numpy()
    if not cinq_m.any():
        cinq_m = np.ones(k, dtype=bool)
    moy_tot, moy_b, moy_att, moy_def = total[cinq_m].mean(), b[cinq_m].mean(), b_att[cinq_m].mean(), b_def[cinq_m].mean()
    score = total - moy_tot + ECHELLE * (b - moy_b)
    c = [noms_c.index(i) for i in ids]
    L = np.linalg.cholesky(C[np.ix_(c, c)] + 1e-10 * np.eye(k))
    rangs = np.empty((tirages, k), np.int16)
    for t in range(tirages):
        q = {u: rng.uniform(*w) for u, w in INTERVALLES.items()}
        a_, z_ = np.bincount(code, sum(par_match(q, rng.poisson(1, len(d)))), k), (net + L @ rng.standard_normal(k)) * vol(q)
        rangs[t, np.argsort(-(a_ - a_[cinq_m].mean() + q["force_m1"] * ECHELLE * (z_ - z_[cinq_m].mean())))] = np.arange(1, k + 1)
    g = d.groupby("player_id")
    t = pd.DataFrame({"poste": g.poste.first().reindex(ids), "championnat": champ, "minutes": g.minutes.sum().reindex(ids),
                      "buts": g.buts.sum().reindex(ids), "passes": g.passes_d.sum().reindex(ids), "finition": T[0], "creation": T[1], "construction": T[2], "penaltys_v": T[3],
                      "prevention": T_prev, "controle_def": T_def, "impact": ECHELLE * (b - moy_b), "impact_att": ECHELLE * (b_att - moy_att), "impact_def": ECHELLE * (b_def - moy_def),
                      "score": score, "p1": (rangs == 1).mean(0), "p3": (rangs <= 3).mean(0), "p10": (rangs <= 10).mean(0),
                      "r_bas": np.percentile(rangs, 5, axis=0, method="nearest"), "r_haut": np.percentile(rangs, 95, axis=0, method="nearest")}, index=ids)
    t["rang_poste"] = t.groupby("poste").score.rank(ascending=False).astype(int)
    t = t.sort_values("score", ascending=False)
    t["rang"] = np.arange(1, len(t) + 1)
    return t, d, float(moy_tot), tous, t_gk

def forces(brut, fx, mt):
    """Niveau de chaque equipe avant chaque match, ramene sur la meme echelle entre championnats."""
    mt = mt.join(elo_clubs(brut, fx), on="match_id")
    q = mt.type.eq("selection").to_numpy()
    mt.loc[q, ["Eh", "Ea"]] = elo_selections(brut, mt[q])
    ligue = {(r.saison, i): r.competition for r in mt[mt.competition.isin(LIGUES)].itertuples() for i in (r.home_team_id, r.away_team_id)}
    grand = np.array([(a, h) in ligue or (a, v) in ligue for a, h, v in zip(mt.saison, mt.home_team_id, mt.away_team_id)])
    mt = mt[~mt.competition.isin(AJOUTS.values()) | mt.type.eq("selection") | grand].reset_index(drop=True)      # coupes : seuls comptent les matchs d'un club des cinq championnats ; les selections restent pour l'analyse
    for c in ("home", "away"):
        mt[f"E{c[0]}_c"] = mt[f"E{c[0]}"] + [OFF[ligue[k]] if k in ligue else DIVISIONS if cp in COUPES.values() else 0.0 for cp, k in zip(mt.competition, zip(mt.saison, mt[f"{c}_team_id"]))]
    return mt, ligue

def calcule(brut, s, jusqu_a, tirages=10000, options=None):
    options = options or OPTIONS
    UTILISES.clear()
    rng, t0 = np.random.default_rng(42), time.time()
    dit = lambda m: print(f"[{time.time() - t0:4.0f} s] {m}", flush=True)
    fx, mt = calendrier(brut, s, jusqu_a, options)
    mt, ligue = forces(brut, fx, mt)
    mt["Eh_brut"], mt["Ea_brut"] = mt.Eh, mt.Ea
    lg = mt[(mt.saison == s) & mt.competition.isin(LIGUES)]
    fini = not (mt[mt.saison == s].date > jusqu_a).any() and mt[(mt.saison == s) & mt.home_score.notna()].date.max() < jusqu_a
    avancement = float(lg.home_score.notna().mean()) if (lg.date > jusqu_a).any() else 1.0      # 2019/20 : la Ligue 1 arretee compte comme finie
    dit(f"{s}/{s + 1 - 2000} : {lg.home_score.notna().sum()} matchs de championnat sur {len(lg)} ({avancement:.0%})")
    jm = joueurs(brut, mt, s)
    ctx = contexte(mt, jm, s, rng)
    dit(f"{len(jm)} lignes joueur-match, enjeu simule")
    seg = segments(brut, mt, s, options["xg_partout"])
    dit(f"{len(seg)} periodes de jeu")
    tirs_df = tirs(brut, list(mt.match_id[mt.saison == s]))
    t, d, moyenne, tous, t_gk = merite(jm, ctx, seg, s, avancement, tirages, rng, options, tirs_df=tirs_df)
    dit(f"{len(t)} joueurs classes")
    import actions
    try:                                                     # information des fiches, hors du score : ne bloque jamais le calcul
        prog = actions.progression(brut, mt[mt.saison == s], jm, ctx) if s >= 2017 else None      # son modele a appris sur 2013-2017
        dit("progression du ballon")
    except Exception as e:
        prog = None
        print(f"::warning::Progression du ballon indisponible : {type(e).__name__} {e}")
    import empreinte
    joues, vus = mt[(mt.saison == s) & mt.home_score.notna()], set(jm.match_id)
    gr = joues.competition.isin(LIGUES)
    part = lambda x: {"joues": len(x), "avec_statistiques": int(x.match_id.isin(vus).sum())}
    couverture = {"championnats": part(joues[gr]), "autres": part(joues[~gr]),
                  "selections_hors_score": part(joues[joues.competition.isin(SELECTIONS_SUPP.values())])}
    return {"sources": empreinte.sources(UTILISES), "couverture": couverture, "t": t, "gardiens": t_gk, "d": d, "jm": jm, "progression": prog, "apports": tous, "moyenne": moyenne, "avancement": avancement, "fini": bool(fini), "dernier": lg.date[lg.home_score.notna()].max(), "matchs": mt[mt.saison == s]}

# ---------- fichiers de l'application ----------
USAGE = {"Osvaldo Gaitán": "Nicolás Gaitán", "Luis Valencia": "Antonio Valencia", "Gervais Gervinho": "Gervinho", "Alberto Costa": "Tino Costa", "Soldado": "Roberto Soldado", "Piqué": "Gerard Piqué", "Aduriz": "Aritz Aduriz", "Beñat": "Beñat Etxebarria",
         "Gnégnéri Touré": "Yaya Touré", "Muhammed Aktürkoğlu": "Kerem Aktürkoğlu", "Mohamed Zabiri": "Yassir Zabiri", "Alexander Freeman": "Alex Freeman", "Jacob Maguire": "Harry Maguire", "Matthew Targett": "Matt Targett", "Matthew Doherty": "Matt Doherty", "Marc Kempf": "Marc-Oliver Kempf", "Nicolás Paz": "Nico Paz", "Treymaurice Nyoni": "Trey Nyoni", "Dayotchanculle Upamecano": "Dayot Upamecano", "Jonathan Evans": "Jonny Evans", "Daniel Carvajal": "Dani Carvajal", "Badobre Agbadou": "Emmanuel Agbadou", "Addji Guéhi": "Marc Guéhi", "Alexander Iwobi": "Alex Iwobi",
         "Diop Spence": "Djed Spence", "Oluwafikayomi Tomori": "Fikayo Tomori", "Onyinye Ndidi": "Wilfred Ndidi", "Mathis Cherki": "Rayan Cherki", "Xavier Simons": "Xavi Simons", "Joseph Gomez": "Joe Gomez", "Yeray": "Yeray Álvarez",
         "Kevin Abraham": "Tammy Abraham", "Yuri": "Yuri Berchiche"}
CODE = {"Ligue des champions": "C1", "FIFA World Cup": "CM", **{c: "CH" for c in LIGUES}, **{c: "CN" for c in COUPES.values()}, **{c: "SU" for c in SUPERCOUPES.values()}, **{c: "EU" for c in EUROPE.values()}}

def nom_complet(court, prenom):
    """« K. Mbappé » devient « Kylian Mbappé »."""
    x = re.match(r"^\S\.\s+(.+)$", str(court))
    n = f"{str(prenom).split()[0]} {x[1]}" if x and str(prenom) not in ("None", "nan", "") else str(court)
    return USAGE.get(n, n)

def noms_usuels(jm):
    connus = json.loads((MODELES / "joueurs_opta.json").read_text(encoding="utf-8"))
    u = jm.drop_duplicates("player_id", keep="last").set_index("player_id")
    return {i: connus[i]["nom"] if i in connus else nom_complet(a, b) for i, a, b in zip(u.index, u.player_name, u.first_name)}, {i: connus[i]["id"] if i in connus else f"o_{i}" for i in u.index}

def exporte(o, s, dossier, etat, brut, vote=None):
    """vote : resultat officiel et vote prevu (calcul/publie.py) ; absent tant que la saison n'est pas finie."""
    import empreinte
    import niveau
    import postes, complements
    t, d, jm = o["t"], o["d"], o["jm"]
    noms, tous = noms_usuels(jm)
    points = vote["points"] if vote else {}
    rv = vote["part"].rank(ascending=False).astype(int) if vote else {}
    rang_off = {i: k for k, i in vote["rang_officiel"].items()} if vote else {}
    choix = [i for i in t.index if t["rang"][i] <= 60 or i in points or (vote and rv[i] <= 15)]
    ident = tous
    club = jm[jm.type == "club"].sort_values("date").groupby("player_id").team_name.last()
    N = niveau.volet(etat, o["apports"], s, o["avancement"], json.loads(niveau.FICHIER.read_text(encoding="utf-8")))
    liste, fiches = niveau.export(N, choix, noms, ident, club)
    r = lambda v, k=1: round(float(v), k)
    prog = o["progression"]
    prog = prog.reindex(t.index).dropna() if prog is not None else pd.Series(dtype=float)
    rang_prog = prog.rank(ascending=False, method="min").astype(int)
    parmi = prog.groupby(t.poste.reindex(prog.index))
    rang_prog_p, taille_p = parmi.rank(ascending=False, method="min").astype(int), parmi.transform("size")
    J = []
    for i in choix:
        x, m = t.loc[i], d[d.player_id == i]
        g, h = m[m.a_xg.fillna(False).astype(bool)], m[m.a_actions.fillna(False).astype(bool)]
        J.append({"id": ident[i], "nom": noms[i], "club": None if pd.isna(club.get(i)) else str(club.get(i)), "championnat": None if pd.isna(x.championnat) else str(x.championnat), "poste": x.poste, "rang": int(x["rang"]), "rang_poste": int(x.rang_poste), "score": r(x.score), "p1": r(x.p1, 3), "p3": r(x.p3, 3), "p10": r(x.p10, 3), "fourchette": [int(x.r_bas), int(x.r_haut)],
                  "minutes": int(x.minutes), "matchs": len(m), "buts": int(x.buts), "passes": int(x.passes), "penaltys": int(m.penaltys.fillna(0).sum()), "buts_xg": int(g.npg.fillna(0).sum()), "xg": r(g.npxg.fillna(0).sum()), "passes_xg": int(h.passes_d.fillna(0).sum()), "xa": r(h.xa.fillna(0).sum()),
                  "volets": {"finition": r(x.finition, 2), "creation": r(x.creation, 2), "construction": r(x.construction, 2), "penaltys": r(x.penaltys_v, 2), "prevention": r(x.prevention, 2), "controle_def": r(x.controle_def, 2), "impact": r(x.impact, 2), "impact_att": r(x.impact_att, 2), "impact_def": r(x.impact_def, 2)}, "rang_officiel": rang_off.get(i), "points": points.get(i, 0), "rang_votants": int(rv[i]) if vote else None, "part_votants": r(vote["part"][i], 4) if vote else None,
                  "progression": {"valeur": r(prog[i]), "rang": int(rang_prog[i]), "sur": len(prog), "rang_poste": int(rang_prog_p[i]), "sur_poste": int(taille_p[i])} if i in prog.index else None,
                  "niveau": fiches.get(i),
                  "parcours": [[str(a)[:10], r(b, 2), 0 if pd.isna(c) else int(c), 0 if pd.isna(e) else int(e), CODE.get(k, "SE")] for a, b, c, e, k in zip(m.date, m.apport, m.buts, m.passes_d, m.competition)]})
    lg = o["matchs"][o["matchs"].competition.isin(LIGUES)]
    mult = json.loads((MODELES / "m3_v2.json").read_text(encoding="utf-8"))["multiplicateurs"]
    t_gk = o.get("gardiens")
    G_list = []
    if t_gk is not None and not t_gk.empty:
        for i, x in t_gk.iterrows():
            G_list.append({
                "id": ident.get(i, f"o_{i}"),
                "nom": noms.get(i, str(i)),
                "club": None if pd.isna(club.get(i)) else str(club.get(i)),
                "championnat": None if pd.isna(x.championnat) else str(x.championnat),
                "poste": "Goalkeeper",
                "rang_poste": int(x.rang_poste),
                "score": r(x.score),
                "p1_poste": r(x.p1_poste, 3),
                "p3_poste": r(x.p3_poste, 3),
                "p10_poste": r(x.p10_poste, 3),
                "fourchette_poste": [int(x.r_bas), int(x.r_haut)],
                "minutes": int(x.minutes),
                "matchs": int(x.matchs),
                "volets": {"arrets": r(x.arrets, 2), "penaltys": r(x.penaltys_gk, 2), "surface": r(x.surface, 2), "relance": r(x.relance, 2)},
            })
    sortie = {"modele": empreinte.modele(), "couverture": o["couverture"], "saison": s, "libelle": f"{s}/{s + 1 - 2000}", "edition": s + 1, "vote": "fifa" if 2009 <= s <= 2014 else "france_football", "detail": "partiel" if s < 2017 else "complet", "niveau": "complet", "candidats": len(t), "moyenne": r(o["moyenne"], 3),
              "en_cours": None if o["fini"] or vote else {"dernier_match": str(o["dernier"])[:10], "avancement": r(o["avancement"], 3), "matchs_joues": int(lg.home_score.notna().sum()), "matchs_total": len(lg), "minutes_min": round(MINUTES_PLEINES * o["avancement"])},
              "niveaux": liste, "joueurs": J, "gardiens": G_list, "officiel": [{**x, "id": ident.get(x["id"])} for x in vote["officiel"]] if vote else [], "votants": vote["votants"] if vote else {"statut": "a_venir", "mesures": None, "correlation_merite": None}, "multiplicateurs": mult}
    def _propre(v):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        if isinstance(v, dict):
            return {k: _propre(w) for k, w in v.items()}
        if isinstance(v, list):
            return [_propre(w) for w in v]
        return v
    ecrit = lambda f, x, **k: (dossier / f).write_text(json.dumps(_propre(x), ensure_ascii=False, allow_nan=False, **k), encoding="utf-8")
    ecrit(f"saison_{s}.json", sortie)
    empreinte.inscrit(dossier, s, sortie["modele"], o["sources"], o["couverture"])
    P = json.loads((dossier / "postes.json").read_text(encoding="utf-8"))
    P["qualites"], P["poids"] = postes.QUALITES, postes.POIDS
    if s < 2011:                                             # 2007-2010 : identites et actions incompletes -> bloquer XI et Par poste
        P["saisons"].pop(str(s), None)
        ecrit("postes.json", P, separators=(",", ":"))
        print("Ecrit :", f"saison_{s}.json,", len(J), "joueurs ; postes/XI bloques pour 2007-2010")
        return ident
    jp = jm[~jm.competition.isin([*AJOUTS.values(), *AUTRES.values()])].reset_index(drop=True)
    evites = postes.gardiens(tirs(brut, list(set(jp.match_id))), jp)
    jp["dribbles"], jp["dribbles_connus"] = complements.dribbles(brut, jp)
    rp, xi = postes.classe(jp, ACTIONS, CINQ, MINUTES_PLEINES * o["avancement"], np.random.default_rng(42))
    P["saisons"][str(s)] = postes.volet_application(rp, xi, evites[evites.minutes >= MINUTES_PLEINES * o["avancement"]], noms, ident, o["avancement"])
    ecrit("postes.json", P, separators=(",", ":"))
    print("Ecrit :", f"saison_{s}.json,", len(J), "joueurs ; en tete :", ", ".join(f"{j['nom']} {j['score']}" for j in J[:10]))
    for g, v in P["saisons"][str(s)]["postes"].items():
        print(" ", g, v["effectif"], ":", ", ".join(j["nom"] for j in v["joueurs"][:6]))
    return ident

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("saison", type=int, help="annee de debut : 2026 pour 2026/27")
    a.add_argument("--jusqu-a", default=None, help="ignorer les matchs apres cette date (AAAA-MM-JJ)")
    a.add_argument("--brut", type=Path, default=RACINE / "brut", help="dossier des fichiers sources")
    a.add_argument("--sortie", type=Path, default=DONNEES)
    a.add_argument("--tirages", type=int, default=10000)
    x = a.parse_args()
    if x.sortie == DONNEES and (DONNEES / f"saison_{x.saison}.json").exists() and json.loads((DONNEES / f"saison_{x.saison}.json").read_text(encoding="utf-8"))["officiel"]:
        sys.exit("Saison deja votee : passe par calcul/toutes.py, qui recalcule aussi les votes.")
    x.brut.mkdir(parents=True, exist_ok=True)
    jour = pd.Timestamp(x.jusqu_a) if x.jusqu_a else pd.Timestamp.today().normalize()
    import analyse
    import niveau
    o, etat = calcule(x.brut, x.saison, jour, x.tirages), niveau.lit_depart(x.saison)
    exporte(o, x.saison, x.sortie, etat, x.brut)
    analyse.cours(o, x.saison, niveau.volet(etat, o["apports"], x.saison, o["avancement"], json.loads(niveau.FICHIER.read_text(encoding="utf-8"))), x.sortie)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                   # message visible sur la page de l'action GitHub
        print(f"::error::{type(e).__name__} : {e}")
        raise
