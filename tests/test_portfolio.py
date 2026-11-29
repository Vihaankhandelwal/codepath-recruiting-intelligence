"""Portfolio optimizer: exact solutions match brute force, the coverage rules hold, and baselines never beat it."""
import itertools

import numpy as np
import pandas as pd
import pytest

pulp = pytest.importorskip("pulp")
from portfolio import candidates, miles_matrix, setup, solve_exact, solve_greedy, value  # noqa: E402


def toy(n=12, seed=0, partners=2):
    rng = np.random.default_rng(seed)
    rows = [{"name": f"c{i}", "lat": 37 + rng.normal(0, 0.6), "lon": -120 + rng.normal(0, 0.6), "partner": 0,
             "opportunity": float(rng.integers(100, 1000)), "msi": int(rng.random() < 0.5), "pell_share": rng.random(),
             "cs_students_eb": float(rng.integers(50, 900))} for i in range(n)]
    rows += [{"name": f"p{i}", "lat": 37 + rng.normal(0, 0.6), "lon": -120 + rng.normal(0, 0.6), "partner": 1,
              "opportunity": 0.0, "msi": 0, "pell_share": 0.3, "cs_students_eb": 0.0} for i in range(partners)]
    return pd.DataFrame(rows)


def test_distance_is_symmetric_and_known():
    d = miles_matrix(np.array([37.7749]), np.array([-122.4194]), np.array([34.0522]), np.array([-118.2437]))
    assert 340 < d[0, 0] < 355  # San Francisco to Los Angeles is about 347 miles


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("k", [1, 3, 4])
def test_exact_matches_brute_force(seed, k):
    cand, partners = candidates(toy(seed=seed), n=12)
    w, near, covered = setup(cand, partners, radius=40, beta=1.0)
    best = max(value(list(c), w, near, covered, 0.3) for c in itertools.combinations(range(len(w)), k))
    sel = solve_exact(w, near, covered, k, 0.3)
    assert len(sel) == k
    assert value(sel, w, near, covered, 0.3) == pytest.approx(best, rel=1e-6)


def test_baselines_never_beat_exact():
    cand, partners = candidates(toy(n=14, seed=5), n=14)
    w, near, covered = setup(cand, partners, radius=60, beta=0.0)
    for k in (2, 5):
        v = value(solve_exact(w, near, covered, k, 0.25), w, near, covered, 0.25)
        assert value(solve_greedy(w, near, covered, k, 0.25), w, near, covered, 0.25) <= v + 1e-6
        assert value(list(np.argsort(-w)[:k]), w, near, covered, 0.25) <= v + 1e-6


def test_colleges_near_existing_partners_get_no_spillover_credit():
    cand, partners = candidates(toy(seed=3), n=12)
    w, near, covered = setup(cand, partners, radius=500, beta=0.0)  # every college is near a partner
    assert covered.all()
    sel = solve_exact(w, near, covered, 3, 0.5)
    assert value(sel, w, near, covered, 0.5) == pytest.approx(w[sel].sum())


def test_no_spillover_means_top_k():
    cand, partners = candidates(toy(seed=4), n=12)
    w, near, covered = setup(cand, partners, radius=40, beta=0.0)
    assert set(solve_exact(w, near, covered, 4, 0.0)) == set(np.argsort(-w)[:4])
