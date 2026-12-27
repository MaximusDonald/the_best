"""Recalcule toutes les saisons avec le meme modele, puis reapprend les votants et reecrit l'application.

    python calcul/toutes.py --brut brut --cache cache            environ 30 minutes
Regle du projet : toutes les saisons ont le meme calcul. A relancer des que calcul/saison.py ou un reglage change."""
import argparse, json, pickle
from pathlib import Path

import pandas as pd

import saison as S

PREMIERE, PASSE = 2017, (2014, 2015, 2016)                 # le Niveau de 2017/18 a besoin des saisons d'avant

def resultats(s, brut, cache, jusqu_a=None, tirages=10000):
    f = cache / f"{s}{'_' + jusqu_a if jusqu_a else ''}.pkl"
    if not f.exists():
        o = S.calcule(brut, s, pd.Timestamp(jusqu_a) if jusqu_a else pd.Timestamp(s + 1, 8, 31), tirages)
        f.write_bytes(pickle.dumps({k: v for k, v in o.items()}))
    return pickle.loads(f.read_bytes())

def ancienne(s, brut, cache):
    f = cache / f"passe_{s}.pkl"
    if not f.exists():
        S.apports_seuls(brut, s).to_pickle(f)
    return pd.read_pickle(f)

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    a.add_argument("--cache", type=Path, default=S.RACINE / "cache")
    a.add_argument("--jusqu-a", default=None, help="date d'arret de la saison en cours (AAAA-MM-JJ)")
    a.add_argument("--calcul-seul", action="store_true")
    x = a.parse_args()
    x.cache.mkdir(parents=True, exist_ok=True)
    jour = pd.Timestamp(x.jusqu_a) if x.jusqu_a else pd.Timestamp.today().normalize()
    courante = jour.year - (jour.month < 8)
    O = {s: resultats(s, x.brut, x.cache) for s in range(PREMIERE, courante)}
    if not x.calcul_seul:
        import publie
        publie.tout(O, courante, S.calcule(x.brut, courante, jour), x.brut, {s: ancienne(s, x.brut, x.cache) for s in PASSE})
