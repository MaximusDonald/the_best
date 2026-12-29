"""Reentrainement natif sur Opta des 5 modeles LightGBM M2 (AG-5).

Respecte strictement la separation temporelle pre-enregistree dans docs/plan_antigravity.md :
  - Train : 2013/14 - 2021/22 (9 saisons)
  - Val   : 2022/23 - 2023/24 (2 saisons)
  - Test  : 2011/12 - 2012/13 et 2024/25 - 2025/26 (hors-echantillon)
"""
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd

TRAIN_SAISONS = tuple(range(2013, 2022))
VAL_SAISONS = (2022, 2023)
TEST_SAISONS = (2011, 2012, 2024, 2025)
FEATURES = ["sp", "minutes", "lam", "lam_a", "titu", "est_sel"]
CIBLES = {"buts": "npg", "xg": "npxg", "passes": "passes_d", "xa": "xa", "constr": "constr"}


def entraine_un(df: pd.DataFrame, cible: str, train_idx: np.ndarray, val_idx: np.ndarray, cats: list[str]) -> tuple[lgb.Booster, dict]:
    """Entraine un booster LightGBM Poisson sur `train_idx` avec arret precoce sur `val_idx`."""
    X = df[FEATURES].copy()
    X["sp"] = pd.Categorical(X["sp"].where(X["sp"].isin(cats), "inconnu"), categories=cats)
    y = df[cible].clip(lower=0.0).to_numpy(float)
    w = df["minutes"].clip(1.0, 130.0).to_numpy(float) / 90.0
    offset = np.log(w)

    ds_tr = lgb.Dataset(X.iloc[train_idx], label=y[train_idx], init_score=offset[train_idx], categorical_feature=["sp"])
    ds_va = lgb.Dataset(X.iloc[val_idx], label=y[val_idx], init_score=offset[val_idx], categorical_feature=["sp"], reference=ds_tr)

    params = {
        "objective": "poisson",
        "metric": "poisson",
        "learning_rate": 0.03,
        "num_leaves": 15,
        "min_data_in_leaf": 100,
        "feature_fraction": 0.85,
        "monotone_constraints": [0, 0, 1, -1, 0, 0],
        "verbose": -1,
        "seed": 42,
    }
    booster = lgb.train(params, ds_tr, num_boost_round=1200, valid_sets=[ds_va], callbacks=[lgb.early_stopping(50, verbose=False)])
    pred_va = np.exp(booster.predict(X.iloc[val_idx], raw_score=True) + offset[val_idx])
    ratio_va = float(y[val_idx].sum() / max(pred_va.sum(), 1e-6))
    return booster, {"best_iteration": int(booster.best_iteration), "ratio_val": round(ratio_va, 4)}
