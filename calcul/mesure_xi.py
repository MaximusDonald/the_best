"""Mesure la regularite pairs/impairs et la correlation note/minutes du XI par poste (etapes 4.2 et 4.3).

Construit `jp` exactement comme `saison.exporte()` : tous les matchs hors AJOUTS et AUTRES,
avec les dribbles de `complements.dribbles()`. Evalue separement les saisons de reglage
(2015-2018, 2020-2021) et les saisons gardees a part (2022-2025).

Usage :
    python calcul/mesure_xi.py [--brut brut] [--cache path/to/cache]
"""
import argparse
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "calcul"))
import complements  # noqa: E402
import postes  # noqa: E402
import saison as S  # noqa: E402

REGLAGE = [2015, 2016, 2017, 2018, 2020, 2021]
GARDEES = [2022, 2023, 2024, 2025]
PLANCHERS = [0.0, -0.5, -0.75, -1.0, -1.5]
POSTES_ORDER = list(postes.POIDS)


def _charge_jp(brut: pathlib.Path, yr: int, cache_dir: pathlib.Path | None) -> pd.DataFrame:
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        fp = cache_dir / f"jp_{yr}.parquet"
        if fp.exists():
            return pd.read_parquet(fp)
    fx, mt = S.calendrier(brut, yr, pd.Timestamp(f"{yr + 1}-08-01"), S.OPTIONS)
    jm = S.joueurs(brut, mt, yr)
    jp = jm[~jm.competition.isin([*S.AJOUTS.values(), *S.AUTRES.values()])].reset_index(drop=True)
    jp["dribbles"], jp["dribbles_connus"] = complements.dribbles(brut, jp)
    if cache_dir is not None:
        jp.to_parquet(cache_dir / f"jp_{yr}.parquet", index=False)
    return jp


def _eval_saison(jp: pd.DataFrame, poss: bool, z0: float):
    old_z0 = postes.VORP_Z0
    postes.VORP_Z0 = z0
    try:
        full, _ = postes.classe(jp, S.ACTIONS, S.CINQ, S.MINUTES_PLEINES, np.random.default_rng(42), possession=poss)
        mids = sorted(jp.match_id.unique())
        pair_ids, imp_ids = set(mids[::2]), set(mids[1::2])
        jp_p = jp[jp.match_id.isin(pair_ids)].reset_index(drop=True)
        jp_i = jp[jp.match_id.isin(imp_ids)].reset_index(drop=True)
        rp_p, _ = postes.classe(jp_p, S.ACTIONS, S.CINQ, S.MINUTES_PLEINES * 0.4, np.random.default_rng(42), possession=poss)
        rp_i, _ = postes.classe(jp_i, S.ACTIONS, S.CINQ, S.MINUTES_PLEINES * 0.4, np.random.default_rng(42), possession=poss)
    finally:
        postes.VORP_Z0 = old_z0

    full = full.reset_index()
    rp_p = rp_p.reset_index()
    rp_i = rp_i.reset_index()
    reg_poste, corr_min = {}, []
    for p in POSTES_ORDER:
        sub_p = rp_p[rp_p.groupe == p][["player_id", "score"]].rename(columns={"score": "vp"})
        sub_i = rp_i[rp_i.groupe == p][["player_id", "score"]].rename(columns={"score": "vi"})
        m = sub_p.merge(sub_i, on="player_id").dropna()
        reg_poste[p] = float(m["vp"].corr(m["vi"])) if len(m) >= 5 else np.nan
        sf = full[full.groupe == p][["score", "minutes"]].dropna()
        if len(sf) >= 5 and sf["minutes"].std() > 0 and sf["score"].std() > 0:
            corr_min.append(float(sf["score"].corr(sf["minutes"])))
    return reg_poste, float(np.nanmean(corr_min)) if corr_min else np.nan


def evalue_lot(jps: dict[int, pd.DataFrame], poss: bool, z0: float):
    par_poste = {p: [] for p in POSTES_ORDER}
    corrs = []
    for yr, jp in jps.items():
        rp, cm = _eval_saison(jp, poss, z0)
        for p in POSTES_ORDER:
            par_poste[p].append(rp[p])
        corrs.append(cm)
    moy_poste = {p: float(np.nanmean(v)) for p, v in par_poste.items()}
    return moy_poste, float(np.nanmean(list(moy_poste.values()))), float(np.nanmean(corrs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brut", type=pathlib.Path, default=RACINE / "brut")
    ap.add_argument("--cache", type=pathlib.Path, default=None)
    args = ap.parse_args()

    jps_reg = {yr: _charge_jp(args.brut, yr, args.cache) for yr in REGLAGE}
    jps_gar = {yr: _charge_jp(args.brut, yr, args.cache) for yr in GARDEES}

    for label, jps in [("REGLAGE (2015-2018, 2020-2021)", jps_reg), ("GARDEES A PART (2022-2025)", jps_gar)]:
        print(f"\n==================== {label} ====================")
        ref_p, ref_m, ref_c = evalue_lot(jps, poss=False, z0=0.0)
        configs = [("main (poss=F, z0=0.0)", False, 0.0)] + [
            (f"poss=T, z0={z0}", True, z0) for z0 in PLANCHERS
        ]
        res = []
        for name, poss, z0 in configs:
            mp, mm, cm = evalue_lot(jps, poss=poss, z0=z0)
            deltas = {p: mp[p] - ref_p[p] for p in POSTES_ORDER}
            worst_p = min(deltas, key=deltas.get)
            ok = (mm >= ref_m - 0.02) and (deltas[worst_p] >= -0.05) and (cm < 0.40)
            res.append((name, mp, mm, mm - ref_m, worst_p, deltas[worst_p], cm, ok))

        print(f"{'Config':24s} | {'RegMoy':7s} | {'dMoy':7s} | {'PirePoste':26s} | {'CorrMin':7s} | {'OK'}")
        print("-" * 92)
        for name, mp, mm, dm, wp, dw, cm, ok in res:
            print(f"{name:24s} | {mm:7.4f} | {dm:+7.4f} | {wp:18s} {dw:+7.4f} | {cm:7.4f} | {ok}")

        print("\nDetail par poste (RegMoy):")
        hdr = f"{'Poste':22s} | " + " | ".join(f"{r[0][:14]:14s}" for r in res)
        print(hdr)
        for p in POSTES_ORDER:
            row = f"{p:22s} | " + " | ".join(f"{r[1][p]:14.4f}" for r in res)
            print(row)


if __name__ == "__main__":
    main()
