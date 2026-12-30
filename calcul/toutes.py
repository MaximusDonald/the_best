"""Recalcule toutes les saisons avec le meme modele, puis reapprend les votants et reecrit l'application.

    python calcul/toutes.py --brut brut --cache cache            environ 1 h 15
Regle du projet : toutes les saisons ont le meme calcul. L'action GitHub le lance d'elle-meme quand l'empreinte du modele change (calcul/empreinte.py)."""
import argparse, json, pickle
from pathlib import Path

import pandas as pd

import empreinte
import saison as S

PREMIERE = 2007                                              # 2007/08 : Ballon d'Or 2008 via ESPN + Opta/pannadata

def garde(nom, brut, cache, calcul):
    """Resultat garde en cache, sauf si le code, un reglage ou un fichier source a change."""
    f = cache / f"{nom}_{empreinte.saison()}.pkl"
    if f.exists():
        x = pickle.loads(f.read_bytes())
        if empreinte.memes_sources(brut, x["sources"]):
            return x["resultat"]
        print(f"{nom} : les fichiers sources ont change, calcul refait.")
    S.UTILISES.clear()
    r = calcul()
    f.write_bytes(pickle.dumps({"sources": empreinte.sources(S.UTILISES), "resultat": r}))
    return r

def resultats(s, brut, cache, jusqu_a=None, tirages=10000):
    jour = pd.Timestamp(jusqu_a) if jusqu_a else pd.Timestamp(s + 1, 8, 31)
    return garde(f"{s}_{jour:%Y%m%d}_{tirages}", brut, cache, lambda: S.calcule(brut, s, jour, tirages))

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--brut", type=Path, default=S.RACINE / "brut")
    a.add_argument("--cache", type=Path, default=S.RACINE / "cache")
    a.add_argument("--jusqu-a", default=None, help="date d'arret de la saison en cours (AAAA-MM-JJ)")
    a.add_argument("--calcul-seul", action="store_true")
    x = a.parse_args()
    x.brut.mkdir(parents=True, exist_ok=True)
    x.cache.mkdir(parents=True, exist_ok=True)
    jour = pd.Timestamp(x.jusqu_a) if x.jusqu_a else pd.Timestamp.today().normalize()
    courante = jour.year - (jour.month < 8)
    O = {s: resultats(s, x.brut, x.cache) for s in range(PREMIERE, courante)}
    if not x.calcul_seul:
        import publie
        publie.tout(O, courante, S.calcule(x.brut, courante, jour), x.brut)
