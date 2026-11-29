"""
Partnership portfolio optimizer: which K colleges should CodePath sign next, as a set?

Ranking colleges one by one ignores two things: a new partner also helps the colleges near it (a shared Tech Fellow,
joint info sessions, a regional cohort, the "regional ecosystems" in CodePath's 2026 roadmap), and colleges already
near an existing partner get some of that help already. This module solves that as a maximal-covering location
problem (Church & ReVelle, 1974) with an exact integer program:

    maximize   sum_j w_j * x_j  +  alpha * sum_j w_j * z_j
    subject to sum_i x_i = K
               z_j <= sum_{i in N(j), i != j} x_i      (j is near a new partner)
               z_j <= 1 - x_j                           (no double count for a partner itself)
               z_j = 0  if j is already near an existing partner
               x binary, 0 <= z <= 1

w_j    value of college j: opportunity (fit score x estimated CS students), times (1 + beta) if j is on the mission
       list (minority-serving or 40%+ Pell). beta = 0 ranks on reach alone.
N(j)   colleges within R miles of j.
alpha  share of a neighbor's value a hub reaches (default 0.25). It is an assumption, so results are reported
       for several values and the default is labelled as such.

It is solved exactly with HiGHS (through PuLP) and compared with two baselines: the top K by the same weighted value
(one-by-one ranking, ignoring neighbors), and the
greedy heuristic, which has a (1 - 1/e) guarantee for this kind of coverage objective.

Usage: python3 portfolio.py --scored data/all_scored.csv --out data/portfolio
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pulp

EARTH_MI = 3958.8


def miles_matrix(lat_a, lon_a, lat_b, lon_b):
    """Great-circle distance in miles between every point in a and every point in b."""
    la1, lo1 = np.radians(lat_a)[:, None], np.radians(lon_a)[:, None]
    la2, lo2 = np.radians(lat_b)[None, :], np.radians(lon_b)[None, :]
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * EARTH_MI * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def candidates(scored: pd.DataFrame, n: int = 300) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Top-n non-partner colleges by opportunity (the demand points and candidate sites), and existing partners."""
    df = scored.dropna(subset=["lat", "lon"])
    cand = df[df.partner == 0].sort_values("opportunity", ascending=False).head(n).reset_index(drop=True)
    cand["mission"] = ((cand.msi == 1) | (cand.pell_share >= 0.4)).astype(int)
    return cand, df[df.partner == 1].reset_index(drop=True)


def setup(cand, partners, radius, beta):
    w = cand.opportunity.to_numpy() * (1 + beta * cand.mission.to_numpy())
    d = miles_matrix(cand.lat.to_numpy(), cand.lon.to_numpy(), cand.lat.to_numpy(), cand.lon.to_numpy())
    near = (d <= radius) & ~np.eye(len(cand), dtype=bool)
    if len(partners):
        dp = miles_matrix(cand.lat.to_numpy(), cand.lon.to_numpy(), partners.lat.to_numpy(), partners.lon.to_numpy())
        covered = (dp <= radius).any(axis=1)
    else:
        covered = np.zeros(len(cand), dtype=bool)
    return w, near, covered


def value(sel, w, near, covered, alpha):
    """Objective for a set of selected indices (used for the baselines and to check the solver)."""
    x = np.zeros(len(w), dtype=bool); x[list(sel)] = True
    reached = near[:, x].any(axis=1) & ~x & ~covered
    return float(w[x].sum() + alpha * w[reached].sum())


def solve_exact(w, near, covered, k, alpha):
    n = len(w)
    prob = pulp.LpProblem("portfolio", pulp.LpMaximize)
    x = [pulp.LpVariable(f"x{i}", cat="Binary") for i in range(n)]
    z = [pulp.LpVariable(f"z{j}", lowBound=0, upBound=0 if covered[j] else 1) for j in range(n)]
    prob += pulp.lpSum(w[i] * x[i] for i in range(n)) + alpha * pulp.lpSum(w[j] * z[j] for j in range(n))
    prob += pulp.lpSum(x) == k
    for j in range(n):
        nb = np.flatnonzero(near[j])
        prob += z[j] <= pulp.lpSum(x[i] for i in nb)
        prob += z[j] <= 1 - x[j]
    prob.solve(pulp.HiGHS(msg=False))
    if pulp.LpStatus[prob.status] != "Optimal":
        raise RuntimeError(f"solver status {pulp.LpStatus[prob.status]}")
    return sorted(i for i in range(n) if x[i].value() > 0.5)


def solve_greedy(w, near, covered, k, alpha):
    sel = []
    for _ in range(k):
        base = value(sel, w, near, covered, alpha)
        best = max((i for i in range(len(w)) if i not in sel), key=lambda i: value(sel + [i], w, near, covered, alpha) - base)
        sel.append(best)
    return sorted(sel)


def run(scored, ks=range(1, 31), radii=(25, 50), betas=(0.0, 1.0), alphas=(0.25,), n=300):
    cand, partners = candidates(scored, n)
    rows = []
    for radius in radii:
        for beta in betas:
            for alpha in alphas:
                w, near, covered = setup(cand, partners, radius, beta)
                for k in ks:
                    opt = solve_exact(w, near, covered, k, alpha)
                    top = list(np.argsort(-w, kind='stable')[:k])  # best one-by-one ranking under the same weights
                    gre = solve_greedy(w, near, covered, k, alpha)
                    v_opt, v_top, v_gre = (value(s, w, near, covered, alpha) for s in (opt, top, gre))
                    x = np.zeros(len(w), dtype=bool); x[opt] = True
                    reached = near[:, x].any(axis=1) & ~x & ~covered
                    rows.append({
                        "k": k, "radius_mi": radius, "mission_weight": beta, "alpha": alpha,
                        "value_optimal": round(v_opt, 1), "value_top_k": round(v_top, 1), "value_greedy": round(v_gre, 1),
                        "gain_vs_top_k": round(v_opt / v_top - 1, 4), "greedy_ratio": round(v_gre / v_opt, 4),
                        "cs_students_partnered": int(cand.cs_students_eb[x].sum()),
                        "cs_students_nearby": int(cand.cs_students_eb[reached].sum()),
                        "mission_share": round(float(cand.mission[x].mean()), 3),
                        "colleges": " | ".join(cand.name[opt]),
                        "nearby_colleges": int(reached.sum()),
                    })
    return pd.DataFrame(rows), cand


def frontier(scored, k=10, radius=50, alpha=0.25, betas=np.linspace(0, 3, 13), n=300):
    """Reach vs. mission trade-off: re-solve with a rising mission weight and record both sides of each solution."""
    cand, partners = candidates(scored, n)
    w0, near, covered = setup(cand, partners, radius, 0.0)
    out = []
    for b in betas:
        w, _, _ = setup(cand, partners, radius, b)
        sel = solve_exact(w, near, covered, k, alpha)
        out.append({"mission_weight": round(float(b), 2), "reach_value": round(value(sel, w0, near, covered, alpha), 1),
                    "mission_share": round(float(cand.mission.iloc[sel].mean()), 3), "colleges": " | ".join(cand.name.iloc[sel])})
    return pd.DataFrame(out)


def sensitivity(scored, k=10, radius=50, beta=1.0, alphas=(0.0, 0.1, 0.25, 0.4), n=300):
    """How much the chosen set depends on the spillover assumption: overlap with the default (alpha = 0.25) set."""
    cand, partners = candidates(scored, n)
    w, near, covered = setup(cand, partners, radius, beta)
    sets = {a: set(solve_exact(w, near, covered, k, a)) for a in alphas}
    ref = sets[0.25] if 0.25 in sets else sets[alphas[len(alphas) // 2]]
    return pd.DataFrame([{"alpha": a, "overlap_with_default": len(s & ref) / k, "colleges": " | ".join(cand.name.iloc[sorted(s)])} for a, s in sets.items()])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--scored", default="data/all_scored.csv")
    ap.add_argument("--out", default="data/portfolio")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    scored = pd.read_csv(a.scored)
    res, cand = run(scored)
    res.to_csv(out / "scenarios.csv", index=False)
    frontier(scored).to_csv(out / "frontier.csv", index=False)
    sensitivity(scored).to_csv(out / "sensitivity.csv", index=False)
    cand[["name", "city", "state", "lat", "lon", "opportunity", "cs_students_eb", "mission"]].to_csv(out / "candidates.csv", index=False)
    d = res[(res.radius_mi == 50) & (res.mission_weight == 1.0) & (res.k == 10)].iloc[0]
    print(f"K=10, 50 mi, mission weight 1: optimal beats top-10 by {d.gain_vs_top_k:.1%}; greedy reaches {d.greedy_ratio:.1%} of optimal")
    print(f"wrote {len(res)} scenarios to {out}")


if __name__ == "__main__":
    main()
