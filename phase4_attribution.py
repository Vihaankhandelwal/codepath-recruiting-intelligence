"""
Phase 4 ("Did it work"): what each outreach channel adds.

Two methods, because each answers a different question:

1. Markov-chain attribution (removal effect). Builds a first-order Markov chain over each
   applicant's touchpoint path (e.g. instagram -> email -> career_center -> enrolled) and asks:
   if a channel disappeared, how many enrollments would be lost? That share is the channel's
   credit. Compared side by side with last-touch credit, which is what most dashboards show.
   This is correlational: it credits channels that sit on paths that convert.

2. Holdout lift (causal). For channels CodePath controls at the school level (the .edu kit,
   Tech Fellow reminders), randomly hold out some schools for a term and compare enrollment per
   school. design_holdout() makes a stratified random split; holdout_lift() reads it out with a
   permutation test, so the answer is "what this channel caused", not just "what it touched".

Input templates: templates/touchpoints_template.csv, templates/holdout_template.csv.
Uses hashed applicant IDs only.

Usage
  python3 phase4_attribution.py --demo --out data/phase4/
  python3 phase4_attribution.py --touchpoints touchpoints.csv --out data/phase4/
  python3 phase4_attribution.py --holdout holdout_results.csv
"""
import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

import validate

START, CONV, NULL = "(start)", "(enrolled)", "(no enrollment)"


def paths_from_touchpoints(tp: pd.DataFrame) -> pd.DataFrame:
    """touchpoints: applicant_id, timestamp, channel, enrolled (0/1 per applicant)."""
    tp = tp.sort_values(["applicant_id", "timestamp"])
    g = tp.groupby("applicant_id")
    return pd.DataFrame({"path": g["channel"].apply(list), "enrolled": g["enrolled"].max()}).reset_index()


def transition_matrix(paths: pd.DataFrame):
    counts = defaultdict(lambda: defaultdict(float))
    for p, y in zip(paths["path"], paths["enrolled"]):
        seq = [START] + list(p) + [CONV if y else NULL]
        for a, b in zip(seq[:-1], seq[1:]):
            counts[a][b] += 1
    states = sorted({s for a in counts for s in [a, *counts[a]]} | {CONV, NULL})
    idx = {s: i for i, s in enumerate(states)}
    T = np.zeros((len(states), len(states)))
    for a, row in counts.items():
        tot = sum(row.values())
        for b, c in row.items():
            T[idx[a], idx[b]] = c / tot
    for s in (CONV, NULL):
        T[idx[s], idx[s]] = 1.0
    return T, idx


def p_convert(T, idx, removed=None):
    """Probability of reaching (enrolled) from (start); a removed channel sends traffic to (no enrollment)."""
    T = T.copy()
    if removed is not None:
        r = idx[removed]
        T[:, idx[NULL]] += T[:, r]
        T[:, r] = 0
        T[r, :] = 0; T[r, idx[NULL]] = 1
    transient = [i for s, i in idx.items() if s not in (CONV, NULL)]
    Q = T[np.ix_(transient, transient)]
    R = T[np.ix_(transient, [idx[CONV]])]
    B = np.linalg.solve(np.eye(len(transient)) - Q, R)
    return float(B[transient.index(idx[START]), 0])


def markov_attribution(paths: pd.DataFrame) -> pd.DataFrame:
    T, idx = transition_matrix(paths)
    base = p_convert(T, idx)
    channels = [s for s in idx if s not in (START, CONV, NULL)]
    removal = {c: (max(0.0, 1 - p_convert(T, idx, c) / base) if base > 0 else 0.0) for c in channels}
    tot = sum(removal.values()) or 1
    conv = int(paths["enrolled"].sum())
    last = paths[paths.enrolled == 1]["path"].map(lambda p: p[-1]).value_counts()
    return (pd.DataFrame({"channel": channels,
                          "removal_effect": [round(removal[c], 4) for c in channels],
                          "markov_share": [round(removal[c] / tot, 4) for c in channels],
                          "markov_enrollments": [round(removal[c] / tot * conv, 1) for c in channels],
                          "last_touch_enrollments": [int(last.get(c, 0)) for c in channels]})
            .sort_values("markov_share", ascending=False).reset_index(drop=True))


def exposure_lift(paths: pd.DataFrame) -> pd.DataFrame:
    """Incremental enrollments per channel from a linear probability model on exposure flags:
    enrolled ~ b0 + sum(b_c * saw_c). Credits a channel for what it adds, not for how many
    paths it sits on. Only unbiased when exposure is not driven by intent (true for random
    holdouts, not for organic search), so it is a cross-check, not the final word."""
    ch = sorted({c for p in paths["path"] for c in p})
    X = np.array([[1.0] + [float(c in set(p)) for c in ch] for p in paths["path"]])
    y = paths["enrolled"].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    inc = {c: max(0.0, beta[i + 1]) * X[:, i + 1].sum() for i, c in enumerate(ch)}
    tot = sum(inc.values()) or 1
    return pd.DataFrame({"channel": ch, "lift_per_exposed_pts": [round(beta[i + 1] * 100, 2) for i in range(len(ch))],
                         "exposure_share": [round(inc[c] / tot, 4) for c in ch]})


def bootstrap_ci(paths: pd.DataFrame, reps=200, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(reps):
        s = paths.iloc[rng.integers(0, len(paths), len(paths))]
        draws.append(markov_attribution(s).set_index("channel")["markov_share"])
    d = pd.concat(draws, axis=1)
    return pd.DataFrame({"share_low": d.quantile(0.05, axis=1).round(4), "share_high": d.quantile(0.95, axis=1).round(4)})


def design_holdout(schools: pd.DataFrame, frac=0.5, seed=0, strata="size_band") -> pd.DataFrame:
    """Stratified random split of schools into 'treat' and 'holdout' for one term."""
    rng = np.random.default_rng(seed)
    out = schools.copy()
    out["arm"] = "treat"
    for _, g in out.groupby(strata):
        k = int(round(len(g) * frac))
        out.loc[rng.choice(g.index, k, replace=False), "arm"] = "holdout"
    return out


def plan_school_holdout(targets: pd.DataFrame, n_schools: int = 120, seed: int = 2027) -> pd.DataFrame:
    """Real holdout plan on the campus target list: take the top n non-partner schools, stratify by
    CS-program size (thirds) and minority-serving status, and split each stratum 50/50 into
    'treat' (gets the new outreach, e.g. the .edu kit and career-center email) and 'holdout'
    (business as usual for one term). Fixed seed, so the split can be published before the term."""
    t = targets.sort_values("opportunity", ascending=False).head(n_schools).copy()
    t["size_band"] = pd.qcut(t["cs_students_eb"].rank(method="first"), 3, labels=["small", "mid", "large"]).astype(str)
    t["stratum"] = t["size_band"] + "/" + np.where(t["msi"] == 1, "msi", "non-msi")
    rng = np.random.default_rng(seed)
    t["arm"] = "treat"
    for _, g in t.groupby("stratum"):
        idx = rng.permutation(g.index.to_numpy())
        t.loc[idx[: len(idx) // 2], "arm"] = "holdout"
        if len(idx) % 2:                       # odd stratum: coin flip for the extra school
            t.loc[idx[-1], "arm"] = rng.choice(["treat", "holdout"])
    return t[["unitid", "name", "state", "cs_students_eb", "msi", "size_band", "stratum", "arm"]].reset_index(drop=True)


def holdout_power(n_per_arm=(30, 50, 100, 150), sd=(1.0, 1.5, 2.0), lifts=(0.5, 1.0, 1.5), reps=400, seed=0) -> pd.DataFrame:
    """Chance a one-term holdout detects a given lift (enrollments per 100 CS students), by
    schools per arm and school-to-school spread (sd). CodePath's real spread is unknown until
    its data is in, so this shows a range; pick the row that matches once a term of data exists."""
    rng = np.random.default_rng(seed)
    rows = []
    for n in n_per_arm:
        for s in sd:
            for lift in lifts:
                hits = 0
                for _ in range(reps):
                    y_t, y_h = rng.normal(3 + lift, s, n), rng.normal(3, s, n)
                    se = np.sqrt(y_t.var(ddof=1) / n + y_h.var(ddof=1) / n)
                    hits += abs(y_t.mean() - y_h.mean()) / se > 1.96
                rows.append({"schools_per_arm": n, "school_sd": s, "true_lift": lift, "power": round(hits / reps, 3)})
    return pd.DataFrame(rows)


def holdout_lift(res: pd.DataFrame, metric="enrollments_per_100_cs", reps=10000, seed=0, strata="size_band") -> dict:
    """Permutation test on school-level outcomes (treat vs holdout). If the split was stratified
    (size_band column present), labels are shuffled within each stratum, matching how schools
    were assigned. p-value uses (hits + 1) / (reps + 1), so it is never reported as exactly 0."""
    rng = np.random.default_rng(seed)
    y, arm = res[metric].to_numpy(float), (res["arm"] == "treat").to_numpy()
    groups = [np.flatnonzero((res[strata] == g).to_numpy()) for g in res[strata].unique()] if strata in res else [np.arange(len(y))]
    diff = y[arm].mean() - y[~arm].mean()
    hits = 0
    for _ in range(reps):
        a = arm.copy()
        for ix in groups:
            a[ix] = rng.permutation(a[ix])
        hits += abs(y[a].mean() - y[~a].mean()) >= abs(diff) - 1e-12
    boots = []
    for _ in range(2000):
        t = np.concatenate([rng.choice(y[ix][arm[ix]], arm[ix].sum()) for ix in groups if arm[ix].any()])
        h = np.concatenate([rng.choice(y[ix][~arm[ix]], (~arm[ix]).sum()) for ix in groups if (~arm[ix]).any()])
        boots.append(t.mean() - h.mean())
    pval = (hits + 1) / (reps + 1)
    return {"treat_mean": round(float(y[arm].mean()), 3), "holdout_mean": round(float(y[~arm].mean()), 3), "lift": round(float(diff), 3),
            "ci90_low": round(float(np.percentile(boots, 5)), 3), "ci90_high": round(float(np.percentile(boots, 95)), 3),
            "p_value": round(float(pval), 4), "p_value_text": "<0.0001" if pval < 0.0001 else f"{pval:.4f}",
            "schools_treat": int(arm.sum()), "schools_holdout": int((~arm).sum())}


# ---------------- demo data with a known answer, used to check the methods ----------------
TRUE_LIFT = {"tech_fellow": 0.10, "career_center": 0.06, "email": 0.05, "instagram": 0.02,
             "organic_search": 0.03, "ai_answer": 0.03}


def demo_touchpoints(n=6000, seed=0):
    """Synthetic journeys where each channel adds a known amount to enrollment odds."""
    rng = np.random.default_rng(seed)
    ch = list(TRUE_LIFT)
    reach = np.array([0.25, 0.30, 0.60, 0.45, 0.35, 0.15])
    rows = []
    for i in range(n):
        seen = [c for c, p in zip(ch, reach) if rng.random() < p] or [rng.choice(ch)]
        order = rng.permutation(seen)
        p = 0.04 + sum(TRUE_LIFT[c] for c in order)
        y = int(rng.random() < min(p, 0.95))
        for k, c in enumerate(order):
            rows.append({"applicant_id": f"a{i}", "timestamp": pd.Timestamp("2027-01-01") + pd.Timedelta(days=int(k)),
                         "channel": c, "enrolled": y})
    return pd.DataFrame(rows)


def demo_holdout(n_schools=120, true_lift=1.2, seed=0):
    rng = np.random.default_rng(seed)
    schools = pd.DataFrame({"unitid": np.arange(n_schools), "size_band": rng.choice(["small", "mid", "large"], n_schools)})
    d = design_holdout(schools, seed=seed)
    base = d["size_band"].map({"small": 2.0, "mid": 3.0, "large": 4.0}) + rng.normal(0, 1.2, n_schools)
    d["enrollments_per_100_cs"] = (base + np.where(d.arm == "treat", true_lift, 0)).clip(0).round(2)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--touchpoints"); ap.add_argument("--holdout")
    ap.add_argument("--out", default="data/phase4/")
    ap.add_argument("--plan-holdout", help="campus target list (data/top_targets.csv) to split into a real holdout plan")
    ap.add_argument("--n-schools", type=int, default=100)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tag = "demo_" if a.demo else ""

    if a.plan_holdout:
        out.mkdir(parents=True, exist_ok=True)
        plan = plan_school_holdout(pd.read_csv(a.plan_holdout), n_schools=a.n_schools)
        plan.to_csv(out / "holdout_plan.csv", index=False)
        pw = holdout_power()
        pw.to_csv(out / "holdout_power.csv", index=False)
        print(plan.groupby(["stratum", "arm"]).size().unstack(fill_value=0).to_string())
        print("\nPower (chance of detecting the lift) by schools per arm, school spread and true lift:")
        print(pw.pivot_table(index=["school_sd", "true_lift"], columns="schools_per_arm", values="power").to_string())
        return
    if a.holdout and not a.demo:
        h = holdout_lift(validate.holdout(a.holdout))
        pd.DataFrame([h]).to_csv(out / "holdout_readout.csv", index=False)
        print("Holdout readout:", h); return
    if not a.demo and not a.touchpoints:
        ap.error("give --touchpoints file.csv, --holdout file.csv, or --demo")
    tp = demo_touchpoints() if a.demo else validate.touchpoints(a.touchpoints)
    paths = paths_from_touchpoints(tp)
    if len(paths) < 300:
        print(f"warning: only {len(paths)} applicant paths; channel shares will be very uncertain (300+ recommended)")
    attr = (markov_attribution(paths).join(bootstrap_ci(paths), on="channel")
            .merge(exposure_lift(paths), on="channel"))
    if a.demo:
        # Check: does the Markov share rank channels the way the known truth does?
        truth = pd.Series(TRUE_LIFT) * pd.Series(dict(zip(TRUE_LIFT, [0.25, 0.30, 0.60, 0.45, 0.35, 0.15])))
        attr["true_share"] = attr["channel"].map((truth / truth.sum()).round(4))
    attr.to_csv(out / f"{tag}attribution.csv", index=False)
    print(f"{len(paths):,} applicant paths, {int(paths.enrolled.sum()):,} enrolled")
    print(attr.to_string(index=False))
    if a.demo:
        from scipy.stats import spearmanr
        rho = spearmanr(attr["markov_share"], attr["true_share"]).statistic
        rho2 = spearmanr(attr["exposure_share"], attr["true_share"]).statistic
        mae_m = (attr.markov_share - attr.true_share).abs().mean(); mae_e = (attr.exposure_share - attr.true_share).abs().mean()
        print(f"\nCheck vs known truth: rank correlation Markov {rho:.2f} (avg error {mae_m:.1%}), "
              f"exposure model {rho2:.2f} (avg error {mae_e:.1%}), last touch over-credits high-reach channels")
        h = holdout_lift(demo_holdout())
        pd.DataFrame([h | {"true_lift": 1.2}]).to_csv(out / f"{tag}holdout_readout.csv", index=False)
        h = {k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in h.items()}
        print("Holdout readout (true lift 1.2 per 100 CS students):", h)
        pd.DataFrame([{"rank_corr_markov_vs_truth": round(rho, 3), "rank_corr_exposure_vs_truth": round(rho2, 3),
                       "avg_error_markov": round(mae_m, 4), "avg_error_exposure": round(mae_e, 4), "holdout_true_lift": 1.2,
                       "holdout_estimated_lift": h["lift"], "holdout_ci90": f"{h['ci90_low']} to {h['ci90_high']}"}]
                     ).to_csv(out / f"{tag}method_check.csv", index=False)


if __name__ == "__main__":
    try:
        main()
    except validate.InputError as e:
        raise SystemExit(f"Input check failed. Nothing was written.\n{e}")
