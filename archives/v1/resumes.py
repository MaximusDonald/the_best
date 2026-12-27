"""Construit les resumes de saison a partir des rapports de Kaggle (resultats/rapport_04 et rapport_05).

Ils permettent d'afficher les vrais classements avant que le calcul complet ait tourne."""
import csv
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parents[1]
r4, r5 = [json.loads((R / "resultats" / f"rapport_0{k}.json").read_text(encoding="utf-8")) for k in (4, 5)]
votes = {}
for v in csv.DictReader(open(R / "donnees" / "votes_ballon_dor.csv", encoding="utf-8")):
    votes.setdefault(int(v["edition"]) - 1, []).append((v["joueur"], int(v["points"])))
AUTRE = {"Gabriel Magalhães": "Gabriel"}
SORTIE = R / "application" / "web" / "donnees"
fiches = {x["joueur"]: x for x in r4["top30_2023"]}
for s in range(2017, 2026):
    J, v5 = {}, r5.get(f"verdict_{s}")
    if v5:
        for x in v5["top20_merite"] + v5["nommes"]:
            J[x["joueur"]] = {"id": x["joueur"], "nom": x["joueur"], "poste": x["poste"], "rang": x["rang_merite"], "score": x["score"], "p1": x["P(1er)"],
                              "p10": x["P(top 10)"], "rang_votants": x["rang_M3"], "part_votants": x["part_M3"],
                              "rang_officiel": int(x["rang_officiel"]) if x["rang_officiel"] else None, "points": int(x["points"])}
            if s == 2023 and x["joueur"] in fiches:
                J[x["joueur"]].update({k: fiches[x["joueur"]][k] for k in ("championnat", "minutes", "buts", "passes")})
    else:
        for k, t in enumerate(r4[f"top10_{s}"]):
            m = re.fullmatch(r"(.+) \((-?[\d.]+), P1 (\d+)%\)", t)
            J[m[1]] = {"id": m[1], "nom": m[1], "rang": k + 1, "score": float(m[2]), "p1": int(m[3]) / 100, "rang_officiel": None, "points": 0}
    officiel, absents = [], {n for n, _ in r5["absents_par_edition"].get(str(s + 1), [])}
    for k, (n, p) in enumerate(votes.get(s, [])):
        cle = n if n in J else AUTRE.get(n)
        officiel.append({"rang": k + 1, "nom": n, "points": p, "id": cle if cle in J else None, "evalue": n not in absents})
        if cle in J:
            J[cle].update(rang_officiel=k + 1, points=p)
    out = {"saison": s, "libelle": f"{s}/{s - 1999}", "edition": s + 1, "niveau": "resume", "joueurs": sorted(J.values(), key=lambda j: j["rang"]), "officiel": officiel,
           "votants": {"statut": "test" if s >= 2024 else "annulee" if s == 2019 else "appris", "mesures": v5["M3"] if v5 else None,
                       "correlation_merite": v5["correlation_merite_votes"] if v5 else None}, "multiplicateurs": r5["m3_multiplicateurs"]}
    f = SORTIE / f"saison_{s}.json"
    if not (f.exists() and json.loads(f.read_text(encoding="utf-8"))["niveau"] == "complet"):
        f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print("9 resumes ecrits")
