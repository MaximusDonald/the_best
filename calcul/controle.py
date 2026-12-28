"""Compare une saison recalculee a la version en ligne. S'arrete en erreur si le nouveau calcul parait faux : rien n'est alors publie.

    python calcul/controle.py ancien.json nouveau.json
"""
import json, os, sys
from pathlib import Path

ancien, nouveau = (json.loads(Path(f).read_text(encoding="utf-8")) for f in sys.argv[1:3])
buts = lambda d: {j["id"]: j["buts"] for j in d["joueurs"]}
a, n = buts(ancien), buts(nouveau)
communs = a.keys() & n.keys()
joues = lambda d: (d["en_cours"] or {"matchs_joues": 10 ** 6})["matchs_joues"]
defauts = []
if joues(nouveau) < joues(ancien) - 3:
    defauts.append(f"moins de matchs qu'avant : {joues(nouveau)} contre {joues(ancien)}")
if not 800 <= nouveau["candidats"] <= 1600:
    defauts.append(f"nombre de joueurs inhabituel : {nouveau['candidats']}")
if len(nouveau["joueurs"]) != 60 or [j["rang"] for j in nouveau["joueurs"]] != list(range(1, 61)):
    defauts.append("classement incomplet")
if len(communs) < 25:
    defauts.append(f"seulement {len(communs)} joueurs communs avec la version precedente")
perdus = [i for i in communs if n[i] < a[i] - 1]             # un but peut etre retire apres coup, pas deux
if perdus:
    defauts.append(f"des joueurs perdent des buts : {[j['nom'] for j in nouveau['joueurs'] if j['id'] in perdus]}")

c = nouveau["en_cours"]
lignes = [f"## Saison {nouveau['libelle']}", "", f"{c['matchs_joues']} matchs de championnat sur {c['matchs_total']}, jusqu'au {c['dernier_match']}." if c else "Saison terminée.", "",
          "| Rang | Joueur | Score | Avant |", "|---|---|---|---|"]
avant = {j["id"]: j["rang"] for j in ancien["joueurs"]}
lignes += [f"| {j['rang']} | {j['nom']} | {j['score']} | {avant.get(j['id'], '-')} |" for j in nouveau["joueurs"][:10]]
lignes += ["", "**Rien n'est publié :** " + " ; ".join(defauts) if defauts else "Contrôles réussis."]
print("\n".join(lignes))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(lignes), encoding="utf-8")
sys.exit(1 if defauts else 0)
