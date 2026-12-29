"""Script d'evaluation grandeur nature (local ou Kaggle) pour AG-1 a AG-4.

Usage (sur Kaggle avec Internet active, ou en local) :
    python tests/eval_ag1_4.py --saisons 2024 --tirages 1000 --zip resultats_ag1_4.zip
"""
import argparse, json, shutil, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "calcul"))

import complements
import postes
import saison


def evalue_saison(brut: Path, sortie: Path, s: int, tirages: int):
    t0 = time.time()
    fin = pd.Timestamp.today().normalize() if s >= 2026 else pd.Timestamp(s + 1, 7, 31)
    o = saison.calcule(brut, s, fin, tirages=tirages)
    duree = round(time.time() - t0, 1)

    t, jm = o["t"], o["jm"]
    noms, _ = saison.noms_usuels(jm)
    t = t.copy()
    t["nom"] = t.index.map(noms)

    jp = jm[~jm.competition.isin([*saison.AJOUTS.values(), *saison.AUTRES.values()])].reset_index(drop=True)
    tirs_df = saison.tirs(brut, list(set(jp.match_id)))
    jp["dribbles"], jp["dribbles_connus"] = complements.dribbles(brut, jp)
    rp, _ = postes.classe(jp, saison.ACTIONS, saison.CINQ, saison.MINUTES_PLEINES * o["avancement"], np.random.default_rng(42))
    gp = postes.classe_gardiens(jp, tirs_df, saison.MINUTES_PLEINES * o["avancement"], np.random.default_rng(42))

    cols_gen = ["rang", "nom", "poste", "championnat", "minutes", "score", "p1", "finition", "creation", "construction", "penaltys_v", "prevention", "controle_def", "impact_att", "impact_def"]
    cols_gk = ["rang", "rang_poste", "nom", "championnat", "minutes", "score", "finition", "penaltys_v", "construction", "creation"]

    resume = {
        "saison": s,
        "duree_s": duree,
        "couverture": o["couverture"],
        "candidats": int(len(t)),
        "gardiens_evalues": int((t.poste == "Goalkeeper").sum()),
        "top25_general": t[cols_gen].head(25).round(3).reset_index(names="id").to_dict("records"),
        "top15_gardiens": t[t.poste == "Goalkeeper"][cols_gk].head(15).round(3).reset_index(names="id").to_dict("records"),
        "top15_milieux_def": t[t.poste.isin(["Midfield", "Defender"])][cols_gen].head(15).round(3).reset_index(names="id").to_dict("records"),
        "par_poste_top5": {
            gr: [{"id": i, "nom": noms.get(i, i), "score": round(float(r.score), 3)} for i, r in rp[(rp.groupe == gr) & (rp.rang <= 5)].sort_values("rang").iterrows()]
            for gr in postes.POIDS
        },
        "gardiens_poste_top5": [{"id": i, "nom": noms.get(i, i), "score": round(float(r.score), 3)} for i, r in gp.head(5).iterrows()] if not gp.empty else [],
    }
    (sortie / f"rapport_ag1_4_{s}.json").write_text(json.dumps(resume, ensure_ascii=False, indent=2), encoding="utf-8")
    t.round(4).to_csv(sortie / f"classement_{s}.csv")
    print(f"[OK] Saison {s} terminee en {duree}s ({len(t)} joueurs, dont {(t.poste == 'Goalkeeper').sum()} gardiens).")
    return resume


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--saisons", type=int, nargs="+", default=[2024])
    p.add_argument("--tirages", type=int, default=1000)
    p.add_argument("--brut", type=Path, default=RACINE / "brut")
    p.add_argument("--sortie", type=Path, default=RACINE / "resultats_ag")
    p.add_argument("--zip", type=Path, default=RACINE / "resultats_ag1_4.zip")
    args = p.parse_args()

    args.brut.mkdir(parents=True, exist_ok=True)
    args.sortie.mkdir(parents=True, exist_ok=True)
    for s in args.saisons:
        evalue_saison(args.brut, args.sortie, s, args.tirages)

    if args.zip:
        archive = shutil.make_archive(str(args.zip.with_suffix("")), "zip", args.sortie)
        print(f"Archive creee : {archive}")


if __name__ == "__main__":
    main()
