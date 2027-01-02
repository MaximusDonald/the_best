"""Empreintes : dit avec quel modele et quelles donnees une saison a ete calculee.

    python calcul/empreinte.py            code 0 si toutes les saisons publiees ont le modele actuel, 1 sinon (recalcul complet necessaire)"""
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "application" / "web" / "donnees"
SORTIES = {"m3_v2.json", "niveau.json", "niveau_depart.json"}   # ecrits par le recalcul complet : resultats, pas reglages
HORS = {"empreinte.py", "controle.py"}                         # ne changent aucun resultat

def _hache(fichiers):
    h = hashlib.sha256()
    for f in sorted(fichiers, key=lambda f: f.relative_to(RACINE).as_posix()):
        h.update(f.relative_to(RACINE).as_posix().encode() + b"\0" + f.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:12]

def reglages():
    return [f for f in (RACINE / "modeles").iterdir() if f.is_file() and f.name not in SORTIES]

def modele():
    """Tout ce qui peut changer un resultat publie : calcul, modeles, reglages, votes."""
    return _hache([f for f in (RACINE / "calcul").iterdir() if f.suffix in (".py", ".txt") and f.name not in HORS] + reglages() + [f for f in (RACINE / "donnees").glob("*.csv")])

def saison():
    """Ce qui peut changer le calcul d'une saison avant les votes et l'export : sert au cache."""
    return _hache([RACINE / "calcul" / n for n in ("saison.py", "complements.py", "actions.py", "gardiens.py", "historique_2008.py", "postes.py", "requirements.txt")] + [RACINE / "donnees" / n for n in ("passes_completees.csv", "fa_cup_2012_2015.csv")] + reglages())

_connus = {}
def fichier(f):
    f = Path(f)
    e = f.stat()
    k = (str(f.resolve()), e.st_size, e.st_mtime_ns)
    if k not in _connus:
        with open(f, "rb") as g:
            _connus[k] = hashlib.file_digest(g, "sha256").hexdigest()
    return {"octets": e.st_size, "sha256": _connus[k], "collecte": datetime.fromtimestamp(e.st_mtime, timezone.utc).strftime("%Y-%m-%d")}

def sources(fichiers):
    return {f.name: fichier(f) for f in sorted(set(fichiers), key=lambda f: f.name)}

def memes_sources(brut, anciennes):
    """Vrai si les fichiers deja presents dans `brut` sont exactement ceux du calcul garde en cache."""
    return bool(anciennes) and all((brut / n).exists() and fichier(brut / n)["sha256"] == x["sha256"] for n, x in anciennes.items())

def inscrit(dossier, s, empreinte_modele, src, couverture):
    """Ajoute une saison au manifeste. Une meme collecte n'est ecrite qu'une fois."""
    f = dossier / "manifeste.json"
    M = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"saisons": {}, "collectes": {}}
    cle = hashlib.sha256(json.dumps({n: x["sha256"] for n, x in src.items()}, sort_keys=True).encode()).hexdigest()[:12]
    M["collectes"][cle] = src
    M["saisons"][str(s)] = {"modele": empreinte_modele, "calcule_le": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "collecte": cle, "matchs": couverture}
    M["saisons"] = dict(sorted(M["saisons"].items()))
    M["collectes"] = {k: v for k, v in M["collectes"].items() if k in {x["collecte"] for x in M["saisons"].values()}}
    f.write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")

def publiees(dossier=DONNEES):
    return {f.stem[7:]: json.loads(f.read_text(encoding="utf-8")).get("modele") for f in sorted(dossier.glob("saison_*.json"))}

if __name__ == "__main__":
    m, p = modele(), publiees()
    autres = [s for s, x in p.items() if x != m]
    print(f"Modele actuel : {m}.", f"Saisons d'un autre modele : {', '.join(autres)}. Recalcul complet." if autres else "Toutes les saisons publiees ont ce modele.")
    sys.exit(1 if autres else 0)
