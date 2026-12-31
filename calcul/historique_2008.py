"""Collecte et mise en cache des saisons 2007/08 a 2010/11 depuis l'API publique ESPN."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

SAISONS_ESPN = (2007, 2008, 2009, 2010)
LIGUES_ESPN = {
    "eng.1": "EPL",
    "esp.1": "La_Liga",
    "ita.1": "Serie_A",
    "ger.1": "Bundesliga",
    "fra.1": "Ligue_1",
    "uefa.champions": "UCL",
    "uefa.europa": "UEL",
    "eng.fa": "FA_Cup",
    "esp.copa_del_rey": "Copa_del_Rey",
    "ger.dfb_pokal": "DFB_Pokal",
    "ita.coppa_italia": "Coppa_Italia",
    "fra.coupe_de_france": "Coupe_de_France",
    "bra.1": "Brazilian_Serie_A",
    "conmebol.libertadores": "CONMEBOL_Libertadores",
}
_CORE = "https://sports.core.api.espn.com/v2/sports/soccer/leagues"
_BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
_HEADERS = {"User-Agent": "the_best/1.0"}

_POSITIONS = {
    "goalkeeper": ("Goalkeeper", "Centre"), "g": ("Goalkeeper", "Centre"), "gk": ("Goalkeeper", "Centre"),
    "center back": ("Defender", "Centre"), "centre back": ("Defender", "Centre"), "defender": ("Defender", "Centre"),
    "cb": ("Defender", "Centre"), "cd": ("Defender", "Centre"), "d": ("Defender", "Centre"), "sw": ("Defender", "Centre"),
    "left back": ("Defender", "Left"), "left wing-back": ("Defender", "Left"), "lb": ("Defender", "Left"), "lwb": ("Defender", "Left"),
    "right back": ("Defender", "Right"), "right wing-back": ("Defender", "Right"), "rb": ("Defender", "Right"), "rwb": ("Defender", "Right"),
    "defensive midfielder": ("Defensive Midfielder", "Centre"), "cdm": ("Defensive Midfielder", "Centre"), "dm": ("Defensive Midfielder", "Centre"),
    "central midfielder": ("Midfielder", "Centre"), "midfielder": ("Midfielder", "Centre"), "cm": ("Midfielder", "Centre"), "m": ("Midfielder", "Centre"),
    "left midfielder": ("Midfielder", "Left"), "lm": ("Midfielder", "Left"),
    "right midfielder": ("Midfielder", "Right"), "rm": ("Midfielder", "Right"),
    "attacking midfielder": ("Attacking Midfielder", "Centre"), "cam": ("Attacking Midfielder", "Centre"), "am": ("Attacking Midfielder", "Centre"),
    "left winger": ("Striker", "Left"), "lw": ("Striker", "Left"), "lf": ("Striker", "Left"),
    "right winger": ("Striker", "Right"), "rw": ("Striker", "Right"), "rf": ("Striker", "Right"),
    "forward": ("Striker", "Centre"), "striker": ("Striker", "Centre"), "center forward": ("Striker", "Centre"),
    "centre forward": ("Striker", "Centre"), "st": ("Striker", "Centre"), "cf": ("Striker", "Centre"), "f": ("Striker", "Centre"),
}


def map_position(nom_pos, abrev="", titulaire=True):
    """Traduit un libelle de poste ESPN vers le couple Opta (position, position_side)."""
    if not titulaire:
        return "Substitute", ""
    for cle in (nom_pos, abrev):
        k = str(cle or "").strip().lower()
        if k in _POSITIONS:
            return _POSITIONS[k]
    return "Midfielder", "Centre"


def parse_minute(clock_str):
    """Extrait la minute entiere depuis une chaine ESPN ('45'+2'' -> 45)."""
    m = re.match(r"^\s*(\d+)", str(clock_str or ""))
    return int(m.group(1)) if m else None


def _get_json(url, timeout=20, retries=5):
    for essai in range(retries):
        req = urllib.request.Request(url, headers=_HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError):
            if essai + 1 < retries:
                time.sleep(0.5 * (2 ** essai))
    return None


def _decoupe_nom(nom_complet):
    parts = str(nom_complet or "").strip().split()
    if not parts:
        return "", "", ""
    if len(parts) == 1:
        return parts[0], "", parts[0]
    return " ".join(parts), parts[0], " ".join(parts[1:])


def _parse_summary(data, match_id, comp, season_str, home_id, away_id):
    """Extrait lignes joueur-match, changements/exclusions et tirs/penaltys d'un summary ESPN."""
    rosters = data.get("rosters") or []
    key_events = data.get("keyEvents") or []
    joueurs_info = {}
    jm_rows = []
    ev_rows = []
    tir_rows = []

    sub_in_set = set()
    sub_out_set = set()
    starter_set = set()
    athlete_team = {}

    for ros in rosters:
        t_raw = str((ros.get("team") or {}).get("id") or "")
        tid = f"espn_t_{t_raw}" if t_raw else ""
        tname = str((ros.get("team") or {}).get("displayName") or "")
        formation = str(ros.get("formation") or "4-4-2")
        for r in ros.get("roster") or []:
            ath = r.get("athlete") or {}
            aid = str(ath.get("id") or "")
            if not aid:
                continue
            pid = f"espn_p_{aid}"
            athlete_team[pid] = tid
            tit = bool(r.get("starter"))
            sin = bool(r.get("subbedIn"))
            sout = bool(r.get("subbedOut"))
            if tit:
                starter_set.add(pid)
            if sin:
                sub_in_set.add(pid)
            if sout:
                sub_out_set.add(pid)
            stats = {s.get("name"): s.get("value", 0) for s in (r.get("stats") or []) if s.get("name")}
            pos_d = r.get("position") or ath.get("position") or {}
            pos_opt, side_opt = map_position(pos_d.get("displayName"), pos_d.get("abbreviation"), tit)
            p_full, first_n, last_n = _decoupe_nom(ath.get("displayName") or ath.get("fullName"))
            joueurs_info[pid] = {
                "match_id": match_id, "player_id": pid, "player_name": p_full,
                "first_name": first_n, "last_name": last_n, "team_id": tid, "team_name": tname,
                "position": pos_opt, "position_side": side_opt, "team_formation": formation,
                "shirt_number": float(r.get("jersey") or 0) if str(r.get("jersey") or "").isdigit() else 0.0,
                "gameStarted": 1.0 if tit else 0.0,
                "goals": float(stats.get("totalGoals", 0) or 0),
                "goalAssist": float(stats.get("goalAssists", 0) or 0),
                "ownGoals": float(stats.get("ownGoals", 0) or 0),
                "saves": float(stats.get("saves", 0) or 0),
                "goalsConceded": float(stats.get("goalsConceded", 0) or 0),
                "penaltyWon": 0.0, "competition": comp, "season": season_str,
                "_subbed_in": sin,
            }

    max_min = 90
    for ke in key_events:
        t_txt = str(((ke.get("type") or {}).get("text")) or "")
        low = t_txt.lower()
        minute = parse_minute((ke.get("clock") or {}).get("displayValue"))
        if minute is None:
            continue
        if "shootout" in low or minute >= 120:
            continue
        if minute > 105:
            max_min = 120
        parts = [f"espn_p_{(p.get('athlete') or {}).get('id')}" for p in (ke.get("participants") or []) if (p.get("athlete") or {}).get("id")]
        tid_raw = str((ke.get("team") or {}).get("id") or "")
        tid = f"espn_t_{tid_raw}" if tid_raw else (athlete_team.get(parts[0], "") if parts else "")

        if "substitution" in low and len(parts) >= 2:
            p_on, p_off = parts[0], parts[1]
            if (p_on in starter_set or p_off in sub_in_set) and not (p_off in starter_set and p_on in sub_in_set):
                p_on, p_off = p_off, p_on
            ev_rows.append({
                "match_id": match_id, "event_type": "substitution", "minute": float(minute),
                "team_id": tid, "player_id": p_on, "player_on_id": p_on, "player_off_id": p_off,
            })
        elif "red card" in low and parts:
            etype = "second_yellow" if "second" in low else "red_card"
            ev_rows.append({
                "match_id": match_id, "event_type": etype, "minute": float(minute),
                "team_id": tid, "player_id": parts[0], "player_on_id": "", "player_off_id": "",
            })
        elif ("goal" in low or "penalty" in low) and parts:
            is_pen = "penalty" in low
            is_og = "own goal" in low
            is_goal = ("goal" in low or "scored" in low) and ("miss" not in low and "saved" not in low)
            if is_goal or is_pen:
                tir_rows.append({
                    "match_id": match_id, "player_id": parts[0], "team_id": tid,
                    "minute": float(minute), "is_goal": bool(is_goal),
                    "situation": "Penalty" if is_pen else "Regular",
                    "xg": np.nan, "xgot": np.nan, "is_own_goal": bool(is_og),
                })

    sub_on_min = {}
    sub_off_min = {}
    red_min = {}
    for ev in ev_rows:
        m = ev["minute"]
        if ev["event_type"] == "substitution":
            if ev["player_on_id"]:
                sub_on_min[ev["player_on_id"]] = min(sub_on_min.get(ev["player_on_id"], max_min), m)
            if ev["player_off_id"]:
                sub_off_min[ev["player_off_id"]] = min(sub_off_min.get(ev["player_off_id"], max_min), m)
        else:
            if ev["player_id"]:
                red_min[ev["player_id"]] = min(red_min.get(ev["player_id"], max_min), m)

    buts_ev = {}
    csc_ev = {}
    buts_equipe = {}
    for t in tir_rows:
        if t["is_goal"]:
            if t["is_own_goal"]:
                csc_ev[t["player_id"]] = csc_ev.get(t["player_id"], 0.0) + 1.0
                other = away_id if t["team_id"] == home_id else home_id
                buts_equipe[other] = buts_equipe.get(other, 0.0) + 1.0
            else:
                buts_ev[t["player_id"]] = buts_ev.get(t["player_id"], 0.0) + 1.0
                buts_equipe[t["team_id"]] = buts_equipe.get(t["team_id"], 0.0) + 1.0

    for pid, row in joueurs_info.items():
        row["goals"] = max(row["goals"], buts_ev.get(pid, 0.0))
        row["ownGoals"] = max(row["ownGoals"], csc_ev.get(pid, 0.0))
        if row["position"] == "Goalkeeper" and row["goalsConceded"] == 0.0:
            opp = away_id if row["team_id"] == home_id else home_id
            row["goalsConceded"] = buts_equipe.get(opp, 0.0)
        tit = row["gameStarted"] == 1.0
        bout = min(sub_off_min.get(pid, max_min), red_min.get(pid, max_min), max_min)
        if tit:
            mins = max(float(bout), 1.0)
        elif pid in sub_on_min:
            mins = max(float(bout - sub_on_min[pid]), 1.0)
        elif row["_subbed_in"]:
            mins = 30.0
        else:
            mins = 0.0
        del row["_subbed_in"]
        if mins > 0:
            row["minsPlayed"] = mins
            jm_rows.append(row)

    return jm_rows, ev_rows, tir_rows


_ESPN_REPO = Path(__file__).resolve().parent.parent / "donnees" / "espn"


def _chemins(brut, s):
    return {
        k: (_ESPN_REPO / f"espn_{k}_{s}.parquet" if (_ESPN_REPO / f"espn_{k}_{s}.parquet").exists() else brut / f"espn_{k}_{s}.parquet")
        for k in ("fx", "jm", "ev", "pen")
    }


def _parse_fx(data, mid, comp, season_str):
    """Extrait la ligne calendrier d'un summary ESPN (header.competitions[0])."""
    comps = (data.get("header") or {}).get("competitions") or []
    if not comps:
        return None
    c0 = comps[0]
    competitors = c0.get("competitors") or []
    home = next((c for c in competitors if c.get("homeAway") == "home"), None)
    away = next((c for c in competitors if c.get("homeAway") == "away"), None)
    if not home or not away:
        return None
    completed = bool(((c0.get("status") or {}).get("type") or {}).get("completed"))
    hid = f"espn_t_{(home.get('team') or {}).get('id')}"
    aid = f"espn_t_{(away.get('team') or {}).get('id')}"
    hs = str(home.get("score", ""))
    as_ = str(away.get("score", ""))
    return {
        "match_id": mid,
        "match_date": str(c0.get("date") or "")[:10],
        "match_status": "Played" if completed else "Fixture",
        "home_team": str((home.get("team") or {}).get("displayName") or ""),
        "away_team": str((away.get("team") or {}).get("displayName") or ""),
        "home_team_id": hid,
        "away_team_id": aid,
        "home_score": float(hs) if completed and hs.isdigit() else np.nan,
        "away_score": float(as_) if completed and as_.isdigit() else np.nan,
        "competition": comp,
        "season": season_str,
    }, completed, hid, aid


def collecte_saison(brut, s, workers=8):
    """Telecharge (si absent du cache) et retourne les 4 tables ESPN de la saison s."""
    chemins = _chemins(brut, s)
    if all(p.exists() for p in chemins.values()):
        return {k: pd.read_parquet(p) for k, p in chemins.items()}

    debut, fin = f"{s}0701", f"{s + 1}0630"
    season_str = f"{s}-{s + 1}"
    taches = []

    for slug, comp in LIGUES_ESPN.items():
        page = 1
        while True:
            url = f"{_CORE}/{slug}/events?dates={debut}-{fin}&limit=1000&page={page}"
            data = _get_json(url, timeout=25)
            if not data:
                break
            for item in data.get("items") or []:
                ref = item.get("$ref") or ""
                eid = ref.rsplit("/", 1)[-1].split("?")[0]
                if eid:
                    taches.append((slug, eid, f"espn_{eid}", comp, season_str))
            if page >= int(data.get("pageCount") or 1):
                break
            page += 1

    fx_rows, jm_all, ev_all, tir_all = [], [], [], []
    if taches:
        def _fetch(item):
            slug, eid, mid, comp, s_str = item
            d = _get_json(f"{_BASE}/{slug}/summary?event={eid}", timeout=20)
            if not d:
                return None, [], [], []
            parsed = _parse_fx(d, mid, comp, s_str)
            if not parsed:
                return None, [], [], []
            fx_r, completed, hid, aid = parsed
            if not completed:
                return fx_r, [], [], []
            jm_r, ev_r, tir_r = _parse_summary(d, mid, comp, s_str, hid, aid)
            return fx_r, jm_r, ev_r, tir_r

        with ThreadPoolExecutor(max_workers=workers) as ex:
            for fut in as_completed([ex.submit(_fetch, t) for t in taches]):
                fx_r, jm_r, ev_r, tir_r = fut.result()
                if fx_r is not None:
                    fx_rows.append(fx_r)
                jm_all.extend(jm_r)
                ev_all.extend(ev_r)
                tir_all.extend(tir_r)

    tables = {
        "fx": pd.DataFrame(fx_rows, columns=["match_id", "match_date", "match_status", "home_team", "away_team", "home_team_id", "away_team_id", "home_score", "away_score", "competition", "season"]),
        "jm": pd.DataFrame(jm_all) if jm_all else pd.DataFrame(columns=["match_id", "player_id", "player_name", "first_name", "last_name", "team_id", "team_name", "position", "position_side", "team_formation", "shirt_number", "minsPlayed", "gameStarted", "goals", "goalAssist", "ownGoals", "saves", "goalsConceded", "penaltyWon", "competition", "season"]),
        "ev": pd.DataFrame(ev_all, columns=["match_id", "event_type", "minute", "team_id", "player_id", "player_on_id", "player_off_id"]),
        "pen": pd.DataFrame(tir_all, columns=["match_id", "player_id", "team_id", "minute", "is_goal", "situation", "xg", "xgot", "is_own_goal"]),
    }
    if len(fx_rows) >= 1500:
        brut.mkdir(parents=True, exist_ok=True)
        for k, df in tables.items():
            df.to_parquet(chemins[k], index=False)
    return tables


def fixtures(brut, saisons):
    """Calendrier ESPN concatene pour les saisons demandees (en ignorant celles hors plage et les doublons de match)."""
    parts = [collecte_saison(brut, a)["fx"] for a in saisons if a in SAISONS_ESPN]
    if not parts:
        return pd.DataFrame()
    fx = pd.concat(parts, ignore_index=True)
    return fx.drop_duplicates(["competition", "season", "match_date", "home_team_id", "away_team_id"], keep="first").reset_index(drop=True)


def _lire_cache_matchs(brut, ids, cle):
    ids_espn = {i for i in ids if str(i).startswith("espn_")}
    if not ids_espn:
        return pd.DataFrame()
    parts = []
    for a in SAISONS_ESPN:
        p = _chemins(brut, a)[cle]
        if p.exists():
            df = pd.read_parquet(p)
            sub = df[df.match_id.isin(ids_espn)]
            if not sub.empty:
                parts.append(sub)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


_CARTE_OPTA = {}
_TABLE_OPTA = {}
_A_VERIFIER = {}


def _norm_club(nom):
    import saison as S
    mots = [m for m in S.norm(nom).split() if m not in {"fc", "cf", "sc", "ac", "cd", "ud", "sd", "ca", "rcd", "rc", "afc", "club", "de", "real"}]
    return " ".join(mots) or S.norm(nom)


def _noms_candidats(pn, fn, ln=""):
    import saison as S
    out = set()
    for cand in (S.nom_complet(pn, fn), pn, f"{fn} {pn}" if fn and pn and " " not in str(pn).strip() else "", f"{fn} {str(ln).split()[0]}" if fn and ln else ""):
        n = S.norm(cand)
        if n:
            out.add(n)
    return out


def _carte_opta(brut):
    """Index Opta {par_nom, infos_par_id} depuis joueurs_opta.json et opta_player_stats 2007-2014."""
    cle = str(brut)
    if cle in _CARTE_OPTA:
        return _CARTE_OPTA[cle]
    import pyarrow.parquet as pq
    import saison as S
    par_nom = {}
    infos = {}

    def _ajoute(pid, nom, club=None, date=None):
        pid = str(pid)
        par_nom.setdefault(nom, set()).add(pid)
        ent = infos.setdefault(pid, {"clubs": set(), "dates": set(), "noms": set()})
        ent["noms"].add(nom)
        if club:
            ent["clubs"].add(_norm_club(club))
        if date:
            ent["dates"].add(str(date)[:10])

    jp = S.MODELES / "joueurs_opta.json"
    if jp.exists():
        for pid, info in json.loads(jp.read_text(encoding="utf-8")).items():
            n = S.norm(info.get("nom", ""))
            if n:
                _ajoute(pid, n)
    st_p = brut / "opta_player_stats.parquet"
    if st_p.exists():
        saisons_opta = [f"{a}-{a + 1}" for a in range(2007, 2012)] + ["2008", "2008 Austria-Switzerland", "2010", "2010 South Africa", "2011", "2011 Argentina"]
        t = pq.read_table(
            st_p,
            columns=["player_id", "player_name", "first_name", "last_name", "team_name", "match_date", "competition", "season"],
            filters=[("season", "in", saisons_opta)],
        ).to_pandas()
        espn_comps = set(LIGUES_ESPN.values()) - {"UCL", "UEL"}
        keep_dt = ~((t.competition.isin(espn_comps)) & (t.season <= "2010-2011"))
        for pid, pn, fn, ln, tn, dt, kd in zip(t.player_id, t.player_name, t.first_name.fillna(""), t.last_name.fillna(""), t.team_name.fillna(""), t.match_date.fillna(""), keep_dt):
            for n in _noms_candidats(pn, fn, ln):
                _ajoute(pid, n, tn, dt if kd else None)
    res = {"par_nom": par_nom, "infos": infos}
    _CARTE_OPTA[cle] = res
    return res


def a_verifier(brut=None):
    """Liste unique (sans doublons) des rapprochements ESPN/Opta incertains laisses separes pour verification."""
    if brut is not None:
        return list(_table_globale(brut)["a_verifier"])
    return list(_A_VERIFIER.values())


def empreinte_cache(brut):
    """Empreinte SHA-256 des fichiers parquet ESPN extraits (reproductibilite 2007-2010)."""
    import hashlib
    out = {}
    for a in SAISONS_ESPN:
        for k, p in _chemins(brut, a).items():
            if p.exists():
                h = hashlib.sha256()
                with open(p, "rb") as f:
                    for bloc in iter(lambda: f.read(1 << 20), b""):
                        h.update(bloc)
                out[p.name] = {"octets": p.stat().st_size, "sha256": h.hexdigest()[:16]}
    return out


def _liens_manuels():
    import hashlib, saison as S
    p = S.MODELES / "espn_opta_liens.json"
    if not p.exists():
        return {}, ""
    txt = p.read_text(encoding="utf-8")
    return json.loads(txt).get("liens", {}), hashlib.sha256(txt.encode("utf-8")).hexdigest()[:16]


def _empreinte_table(brut):
    import hashlib, saison as S
    p_code = Path(__file__)
    h_code = hashlib.sha256(p_code.read_bytes()).hexdigest()[:16]
    p_jo = S.MODELES / "joueurs_opta.json"
    h_jo = hashlib.sha256(p_jo.read_bytes()).hexdigest()[:16] if p_jo.exists() else ""
    p_st = brut / "opta_player_stats.parquet"
    st_meta = {"octets": p_st.stat().st_size, "mtime_ns": p_st.stat().st_mtime_ns} if p_st.exists() else {}
    liens_man, h_liens = _liens_manuels()
    return liens_man, {
        "espn": empreinte_cache(brut),
        "liens_manuels": h_liens,
        "code_h2008": h_code,
        "opta_joueurs": h_jo,
        "opta_stats": st_meta,
    }


def _table_globale(brut):
    """Construit et enregistre une table unique ESPN -> Opta sur tout le cache 2007-2010 avec son empreinte."""
    cle = str(brut)
    liens_man, emp_tot = _empreinte_table(brut)
    if cle in _TABLE_OPTA and _TABLE_OPTA[cle]["empreinte"] == emp_tot:
        return _TABLE_OPTA[cle]
    f_table = brut / "espn_opta_table.json"
    if f_table.exists():
        try:
            saved = json.loads(f_table.read_text(encoding="utf-8"))
            if saved.get("empreinte") == emp_tot and "table" in saved:
                _TABLE_OPTA[cle] = saved
                for x in saved.get("a_verifier", []):
                    _A_VERIFIER[x["espn_id"]] = x
                return saved
        except Exception:
            pass

    carte = _carte_opta(brut)
    par_nom, infos = carte.get("par_nom", {}), carte.get("infos", {})
    fx_parts, jm_parts = [], []
    for a in SAISONS_ESPN:
        ch = _chemins(brut, a)
        if ch["fx"].exists() and ch["jm"].exists():
            fx_parts.append(pd.read_parquet(ch["fx"]))
            jm_parts.append(pd.read_parquet(ch["jm"]))
    if not jm_parts:
        res = {"empreinte": emp_tot, "table": {}, "col_interne": [], "a_verifier": []}
        _TABLE_OPTA[cle] = res
        return res

    fx_all = pd.concat(fx_parts, ignore_index=True)
    if {"competition", "season", "match_date", "home_team_id", "away_team_id"}.issubset(fx_all.columns):
        fx_all = fx_all.drop_duplicates(["competition", "season", "match_date", "home_team_id", "away_team_id"], keep="first")
    fx_dates = dict(zip(fx_all.match_id, fx_all.match_date.astype(str).str[:10]))
    if {"competition", "season"}.issubset(fx_all.columns):
        m_dup_opta = fx_all.competition.isin({"UCL", "UEL"}) & fx_all.season.eq("2010-2011")
        fx_dates_opta = dict(zip(fx_all.loc[~m_dup_opta, "match_id"], fx_all.loc[~m_dup_opta, "match_date"].astype(str).str[:10]))
    else:
        fx_dates_opta = fx_dates
    jm_all = pd.concat(jm_parts, ignore_index=True)
    jm_all = jm_all[jm_all.match_id.isin(fx_dates)].copy()

    col_interne = set()
    if "team_id" in jm_all.columns:
        jm_all["_dt"] = jm_all.match_id.map(fx_dates).fillna("")
        for pid, g in jm_all[jm_all.player_id.astype(str).str.startswith("espn_p_") & jm_all._dt.ne("")].groupby("player_id"):
            if g.groupby("_dt").team_id.nunique().gt(1).any():
                col_interne.add(str(pid))
        if col_interne:
            mask_jm = jm_all.player_id.isin(col_interne)
            jm_all.loc[mask_jm, "player_id"] = jm_all.loc[mask_jm, "player_id"].astype(str) + "_" + jm_all.loc[mask_jm, "team_id"].astype(str)

    import saison as S
    espn_info = {}
    for mid, pid, pn, fn, tn in zip(jm_all.match_id, jm_all.player_id, jm_all.player_name, jm_all.get("first_name", pd.Series("", index=jm_all.index)).fillna(""), jm_all.get("team_name", pd.Series("", index=jm_all.index)).fillna("")):
        pid = str(pid)
        if not pid.startswith("espn_p_"):
            continue
        ent = espn_info.setdefault(pid, {"noms": set(), "clubs": set(), "dates": set(), "label": S.nom_complet(pn, fn)})
        ent["noms"] |= _noms_candidats(pn, fn)
        if tn:
            ent["clubs"].add(_norm_club(tn))
        md = fx_dates_opta.get(mid, "")
        if md:
            ent["dates"].add(md)

    espn_to_opta = {}
    a_verif = {}
    dates_man = {}
    for pid, info_m in liens_man.items():
        opta_m = info_m["opta_id"] if isinstance(info_m, dict) else str(info_m)
        d_espn = espn_info.get(pid, {}).get("dates", set())
        d_opta = infos.get(opta_m, {}).get("dates", set())
        d_prev = dates_man.get(opta_m, set())
        if (d_espn & d_opta) or (d_espn & d_prev):
            a_verif[pid] = {
                "espn_id": pid,
                "nom": espn_info.get(pid, {}).get("label", pid),
                "raison": f"conflit_date_lien_manuel:{opta_m}",
            }
            continue
        espn_to_opta[pid] = opta_m
        if d_espn:
            dates_man[opta_m] = d_prev | d_espn

    for pid, ent in espn_info.items():
        if pid in espn_to_opta:
            continue
        cands = set()
        for n in ent["noms"]:
            cands |= par_nom.get(n, set())
        if not cands:
            continue
        cands = {c for c in cands if not (ent["dates"] & infos[c]["dates"])}
        if not cands:
            a_verif[pid] = {"espn_id": pid, "nom": ent["label"], "raison": "collision_date"}
            continue
        avec_club = [c for c in cands if ent["clubs"] & infos[c]["clubs"]]
        if len(avec_club) == 1:
            espn_to_opta[pid] = avec_club[0]
        elif len(avec_club) > 1:
            a_verif[pid] = {"espn_id": pid, "nom": ent["label"], "raison": f"plusieurs_candidats_club:{len(avec_club)}"}
        else:
            noms_complets = [n for n in ent["noms"] if " " in n]
            cands_complets = set()
            for n in noms_complets:
                cands_complets |= par_nom.get(n, set())
            cands_complets = {c for c in cands_complets if c in cands}
            if len(cands_complets) == 1 and len(ent["clubs"]) <= 3:
                espn_to_opta[pid] = next(iter(cands_complets))
            else:
                a_verif[pid] = {"espn_id": pid, "nom": ent["label"], "raison": f"incertain:{len(cands)}_candidats"}

    par_opta = {}
    for pid, oid in espn_to_opta.items():
        par_opta.setdefault(oid, []).append(pid)
    for oid, pids in par_opta.items():
        if len(pids) > 1:
            dates_vues = set()
            conflit = False
            for pid in pids:
                if pid in liens_man:
                    continue
                d_pid = espn_info.get(pid, {}).get("dates", set())
                if dates_vues & d_pid:
                    conflit = True
                    break
                dates_vues |= d_pid
            if conflit:
                for pid in pids:
                    if pid not in liens_man:
                        espn_to_opta.pop(pid, None)
                        a_verif[pid] = {"espn_id": pid, "nom": espn_info.get(pid, {}).get("label", pid), "raison": f"collision_multi_espn:{oid}"}

    for x in a_verif.values():
        _A_VERIFIER[x["espn_id"]] = x
    res = {"empreinte": emp_tot, "table": espn_to_opta, "col_interne": sorted(col_interne), "a_verifier": sorted(a_verif.values(), key=lambda x: x["espn_id"])}
    _TABLE_OPTA[cle] = res
    if emp_tot["espn"]:
        brut.mkdir(parents=True, exist_ok=True)
        f_table.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return res


def _unifie_ids(brut, df, cols=("player_id",)):
    """Applique la table globale ESPN -> Opta (construite sur tout 2007-2010) sur les colonnes demandees."""
    if df.empty or not any(str(v).startswith("espn_p_") for c in cols if c in df.columns for v in df[c].dropna()):
        return df
    glob = _table_globale(brut)
    col_interne = set(glob["col_interne"])
    table = glob["table"]
    if not col_interne and not table:
        return df
    df = df.copy()
    for c in cols:
        if c in df.columns:
            if col_interne and "team_id" in df.columns:
                mask = df[c].isin(col_interne)
                if mask.any():
                    df.loc[mask, c] = df.loc[mask, c].astype(str) + "_" + df.loc[mask, "team_id"].astype(str)
            if table:
                df[c] = df[c].map(lambda v: table.get(v, v))
    return df


def feuilles(brut, ids, colonnes):
    """Lignes joueur-match ESPN pour les match_id espn_*, alignees sur `colonnes`."""
    df = _unifie_ids(brut, _lire_cache_matchs(brut, ids, "jm"), ("player_id",))
    if df.empty:
        return df
    for c in colonnes:
        if c not in df.columns:
            df[c] = 0.0
    return df[[c for c in dict.fromkeys([*colonnes, "match_id", "team_id", "player_id", "position", "minsPlayed", "gameStarted"])]].copy()


def changements(brut, ids):
    """Remplacements et cartons rouges ESPN pour les match_id espn_*."""
    return _unifie_ids(brut, _lire_cache_matchs(brut, ids, "ev"), ("player_id", "player_on_id", "player_off_id"))


def tirs(brut, ids):
    """Evenements de but et penalty ESPN pour les match_id espn_*."""
    return _unifie_ids(brut, _lire_cache_matchs(brut, ids, "pen"), ("player_id",))
