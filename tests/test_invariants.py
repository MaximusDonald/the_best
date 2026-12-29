"""Tests rapides des invariants mathématiques et structurels de `the_best`."""
import json
import sys
from pathlib import Path
import numpy as np
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "calcul"))

import empreinte
import saison


def test_empreinte_et_manifeste_coherents():
    """Toutes les saisons publiées sont homogènes entre elles et alignées sur manifeste.json."""
    modele_actuel = empreinte.modele()
    assert len(modele_actuel) == 12 and int(modele_actuel, 16) >= 0
    publiees = empreinte.publiees()
    assert len(publiees) >= 16
    assert len(set(publiees.values())) == 1

    manifeste = json.loads((RACINE / "application" / "web" / "donnees" / "manifeste.json").read_text(encoding="utf-8"))
    for s, m in publiees.items():
        assert s in manifeste["saisons"]
        assert manifeste["saisons"][s]["modele"] == m


def test_lam_monotonie_et_symetrie():
    """Plus l'écart Elo est grand et plus le match est à domicile, plus l'espérance de buts augmente."""
    lam_dom = saison.lam("club", 1800, 1600, 1.0)
    lam_neu = saison.lam("club", 1800, 1600, 0.0)
    lam_ext = saison.lam("club", 1800, 1600, -1.0)
    lam_adv = saison.lam("club", 1600, 1800, -1.0)
    assert lam_dom > lam_neu > lam_ext > 0
    assert lam_dom > lam_adv


def test_issues_somme_un():
    """Les probabilités (victoire, nul) issues de Poisson somment dans ]0, 1[."""
    pv, pn = saison.issues(np.array([1.8, 0.9]), np.array([0.9, 1.8]))
    assert np.all((pv > 0) & (pn > 0) & (pv + pn < 1))
    assert pv[0] > pv[1]


def test_retrait_prior_ridge_exact():
    """Vérifie algébriquement la formule M1 : le retrait S[k, k]*lam*b0 annule l'influence du prior personnel."""
    rng = np.random.default_rng(42)
    n_obs, k = 40, 4
    X = rng.normal(size=(n_obs, k))
    y = X @ np.array([0.4, -0.2, 0.1, 0.0]) + rng.normal(scale=0.1, size=n_obs)
    lam = 50.0
    A = X.T @ X + lam * np.eye(k)
    S = np.linalg.inv(A)

    b0_nul = np.zeros(k)
    b0_fort = np.array([5.0, 0.0, 0.0, 0.0])

    b_nul = np.linalg.solve(A, X.T @ y + lam * b0_nul)
    b_fort = np.linalg.solve(A, X.T @ y + lam * b0_fort)

    net_nul = b_nul[0] - lam * S[0, 0] * b0_nul[0]
    net_fort = b_fort[0] - lam * S[0, 0] * b0_fort[0]
    assert np.isclose(net_nul, net_fort, atol=1e-10)


def test_vorp_monotone_sur_minutes():
    """Un décalage VORP max(0, q - z0) * min/3000 évite la pénalisation des joueurs à z < 0 qui jouent plus."""
    z0 = -1.5
    q = -0.4
    score_1800 = max(0.0, q - z0) * (1800 / 3000)
    score_4500 = max(0.0, q - z0) * (4500 / 3000)
    assert score_4500 > score_1800 > 0


def test_conservation_gsaa_centre():
    """La somme des (xGOT - buts) moins la correction de moyenne est exactement nulle."""
    xgot = np.array([1.2, 0.4, 2.1, 0.8])
    buts = np.array([1.0, 1.0, 1.0, 1.0])
    gsaa_brut = xgot - buts
    gsaa_centre = gsaa_brut - gsaa_brut.mean()
    assert np.isclose(gsaa_centre.sum(), 0.0, atol=1e-12)


def test_ag1_genres_et_poids_tour():
    """Les nouvelles competitions AG-1 ont toutes un genre et des poids de tour valides."""
    for comp in ("UEFA Nations League", "Coupe du monde des clubs", "Coupe du Portugal", "Coupe de la Ligue portugaise", "Éliminatoires Euro"):
        g = saison.genre(comp)
        assert g in saison.POIDS_TOUR
        assert len(saison.POIDS_TOUR[g]) == 6


def test_ag1_tours_europe_phase_ligue():
    """Les equipes avec >3 adversaires en phase de ligue ne sont pas classees en phase finale par erreur."""
    import pandas as pd
    rows = []
    teams = ["T1", "T2", "T3", "T4", "T5"]
    for i, a in enumerate(teams):
        for b in teams[i + 1:]:
            rows.append({"home_team_id": a, "away_team_id": b, "date": pd.Timestamp("2025-01-22")})
    df = pd.DataFrame(rows)
    tours = saison.tours_europe(df, 2024, "UCL")
    assert (tours == 0).all()
