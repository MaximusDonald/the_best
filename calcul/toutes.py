"""Recalcule toutes les saisons avec le meme modele, puis reapprend les votants et reecrit l'application.

    python calcul/toutes.py --brut brut --cache cache            environ 1 h 15
Regle du projet : toutes les saisons ont le meme calcul. L'action GitHub le lance d'elle-meme quand l'empreinte du modele change (calcul/empreinte.py)."""
import argparse, json, os, pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

import empreinte
import historique_2008
import saison as S

PREMIERE = 2007                                              # 2007/08 : Ballon d'Or 2008 via ESPN + Opta/pannadata
SCHEMA = 2


def garde(nom, brut, cache, calcul):
    """Resultat garde en cache, sauf si le code, un reglage, le schema ou un fichier source a change."""
    f = cache / f"{nom}_{empreinte.saison()}_s{SCHEMA}.pkl"
    if f.exists():
        x = pickle.loads(f.read_bytes())
        if x.get("schema") == SCHEMA and empreinte.memes_sources(brut, x["sources"]):
            return x["resultat"]
        print(f"{nom} : les fichiers sources ou le schema ont change, calcul refait.")
    S.UTILISES.clear()
    r = calcul()
    f.write_bytes(pickle.dumps({"schema": SCHEMA, "sources": empreinte.sources(S.UTILISES), "resultat": r}))
    return r


def resultats(s, brut, cache, jusqu_a=None, tirages=10000):
    jour = pd.Timestamp(jusqu_a) if jusqu_a else pd.Timestamp(s + 1, 8, 31)
    return garde(f"{s}_{jour:%Y%m%d}_{tirages}", brut, cache, lambda: S.calcule(brut, s, jour, tirages))


def _pretelecharge(brut):
    """Pre-telecharge les fichiers partages avant le calcul parallele pour eviter tout acces concurrent."""
    for nom, base in (
        ("opta_fixtures.parquet", S.OPTA),
        ("opta_player_stats.parquet", S.OPTA),
        ("opta_shot_events.parquet", S.OPTA),
        ("opta_events.parquet", S.OPTA),
        ("opta_xmetrics.parquet", S.OPTA),
        ("opta_xmetrics_bymatch.parquet", S.OPTA),
        ("EloRatings.csv", S.CLUBELO),
        ("Matches.csv", S.CLUBELO),
        ("results.csv", S.SELECTIONS),
    ):
        try:
            S.telecharge(brut, nom, base)
        except Exception:
            pass
    historique_2008.fixtures(brut, historique_2008.SAISONS_ESPN)


def _worker(args):
    s, brut, cache, tirages = args
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    return s, resultats(s, brut, cache, tirages=tirages)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    a.add_argument("--cache", type=Path, default=S.RACINE / "cache")
    a.add_argument("--jusqu-a", default=None, help="date d'arret de la saison en cours (AAAA-MM-JJ)")
    a.add_argument("--workers", type=int, default=1, help="nombre de processus paralleles pour les saisons")
    a.add_argument("--tirages", type=int, default=10000)
    a.add_argument("--calcul-seul", action="store_true")
    x = a.parse_args()
    x.brut.mkdir(parents=True, exist_ok=True)
    x.cache.mkdir(parents=True, exist_ok=True)
    jour = pd.Timestamp(x.jusqu_a) if x.jusqu_a else pd.Timestamp.today().normalize()
    courante = jour.year - (jour.month < 8)
    saisons = list(range(PREMIERE, courante))
    if x.workers > 1:
        _pretelecharge(x.brut)
        with ProcessPoolExecutor(max_workers=x.workers) as ex:
            O = dict(ex.map(_worker, [(s, x.brut, x.cache, x.tirages) for s in saisons]))
    else:
        O = {s: resultats(s, x.brut, x.cache, tirages=x.tirages) for s in saisons}
    if not x.calcul_seul:
        import publie
        publie.tout(O, courante, S.calcule(x.brut, courante, jour, tirages=x.tirages), x.brut)
