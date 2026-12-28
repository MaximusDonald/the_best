"""Compare les saisons recalculees a la version en ligne. S'arrete en erreur si un calcul parait faux ou si les saisons n'ont pas toutes
le meme modele : rien n'est alors publie.

    python calcul/controle.py dossier_ancien dossier_nouveau
"""
import json, os, sys
from pathlib import Path

lit = lambda f: json.loads(f.read_text(encoding="utf-8"))
buts = lambda d: {j["id"]: j["buts"] for j in d["joueurs"]}
joues = lambda d: (d["en_cours"] or {"matchs_joues": 10 ** 6})["matchs_joues"]

def defauts_saison(ancien, nouveau):
    a, n = buts(ancien), buts(nouveau)
    communs, D = a.keys() & n.keys(), []
    if joues(nouveau) < joues(ancien) - 3:
        D.append(f"moins de matchs qu'avant : {joues(nouveau)} contre {joues(ancien)}")
    if not 800 <= nouveau["candidats"] <= 1600:
        D.append(f"nombre de joueurs inhabituel : {nouveau['candidats']}")
    rangs = sorted(j["rang"] for j in nouveau["joueurs"])
    if rangs[:60] != list(range(1, 61)) or (nouveau["en_cours"] and len(rangs) != 60):
        D.append("classement incomplet")
    if len(communs) < 25:
        D.append(f"seulement {len(communs)} joueurs communs avec la version precedente")
    perdus = [i for i in communs if n[i] < a[i] - 1]         # un but peut etre retire apres coup, pas deux
    if perdus:
        D.append(f"des joueurs perdent des buts : {[j['nom'] for j in nouveau['joueurs'] if j['id'] in perdus]}")
    c = nouveau.get("couverture", {}).get("championnats")
    if c and c["avec_statistiques"] < 0.95 * c["joues"]:
        D.append(f"statistiques absentes pour trop de matchs : {c['avec_statistiques']} sur {c['joues']}")
    return D

def main(avant, apres):
    A, N = ({f.name: lit(f) for f in sorted(Path(d).glob("saison_*.json"))} for d in (avant, apres))
    lignes, defauts = [], []
    if manquent := A.keys() - N.keys():
        defauts.append(f"saisons disparues : {sorted(manquent)}")
    modeles = {d.get("modele") for d in N.values()}
    if len(modeles) != 1 or None in modeles:
        defauts.append("les saisons n'ont pas toutes le meme modele : " + ", ".join(f"{d['libelle']} {d.get('modele')}" for d in N.values()))
    for nom, n in N.items():
        a = A.get(nom)
        if a is None or a == n:
            continue
        defauts += [f"{n['libelle']} : {x}" for x in defauts_saison(a, n)]
        c, avant_ = n["en_cours"], {j["id"]: j["rang"] for j in a["joueurs"]}
        lignes += [f"## Saison {n['libelle']}", "", f"{c['matchs_joues']} matchs de championnat sur {c['matchs_total']}, jusqu'au {c['dernier_match']}." if c else "Saison terminée.", "", "| Rang | Joueur | Score | Avant |", "|---|---|---|---|"]
        lignes += [f"| {j['rang']} | {j['nom']} | {j['score']} | {avant_.get(j['id'], '-')} |" for j in n["joueurs"][:10]] + [""]
    ia, ib = Path(avant) / "joueurs" / "index.json", Path(apres) / "joueurs" / "index.json"
    if ia.exists():                                          # donnees de la page Analyse
        if not ib.exists() or len(lit(ib)["joueurs"]) < 0.95 * len(lit(ia)["joueurs"]):
            defauts.append("analyse : des joueurs ont disparu de la recherche")
        elif any(len(list((ib.parent / g).glob("*.json"))) != n for g, n in (("p", 256), ("c", 32))):
            defauts.append("analyse : paquets de joueurs manquants")
    lignes.append("**Rien n'est publié :** " + " ; ".join(defauts) if defauts else f"Contrôles réussis. Modèle {modeles.pop()}, {len(N)} saisons.")
    print("\n".join(lignes))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(lignes), encoding="utf-8")
    return 1 if defauts else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
