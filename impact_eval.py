"""
Impact Evaluation: what CodePath itself adds to internships and salaries, beyond who signs up.

CodePath reports strong outcomes (a $95,000 median first-year salary, 68% landing technical
internships). A skeptic can say motivated students would have done well anyway. This module
compares CodePath completers with similar students who did not take CodePath (for example,
applicants who were waitlisted), so the claim becomes "what CodePath caused".

  1. Propensity score: a logistic model of who took CodePath, from what was known before
     (school type, GPA band, year, first-gen, prior internship, prior coding).
  2. Matching: each participant is compared with its 5 most similar non-participants (nearest
     neighbors on the logit of the propensity score, within a caliper of 0.2 SD), with replacement.
  3. Balance check: standardized mean differences before and after matching (target < 0.1).
  4. Effect (ATT, with regression bias correction for leftover covariate gaps) on internship rate and first-year salary, with bootstrap 95% CIs, and an
     inverse-probability-weighted estimate as a cross-check.
  5. Sensitivity: the E-value says how strong an unmeasured factor (like motivation) would have to
     be to explain the effect away.
  6. A short methods note (methods_note.md) CodePath can share with funders.

--demo simulates applicants where motivation drives both joining and outcomes (so the naive
comparison is biased) and the true CodePath effect is known. Real input:
templates/outcomes_template.csv (hashed IDs, no names).

Usage
  python3 impact_eval.py --demo --out data/impact/
  python3 impact_eval.py --outcomes outcomes.csv --out data/impact/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors

COVARIATES = ["cc", "first_gen", "gpa_band", "year", "prior_internship", "prior_coding", "msi_school"]
LABELS = {"cc": "Community college", "first_gen": "First-generation", "gpa_band": "GPA band (1-4)", "year": "Year in school",
          "prior_internship": "Had an internship before", "prior_coding": "Coded before", "msi_school": "Minority-serving school"}
TRUE_EFFECT = {"internship_pts": 12.0, "salary": 9000.0}


def demo_outcomes(n=6000, seed=0, comparison="waitlisted"):
    """comparison="waitlisted": everyone applied, seats ran out (who got in depends on measured traits,
    not motivation). comparison="non_applicants": similar students who never applied (motivation differs)."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"student_id": [f"h{i:05d}" for i in range(n)],
                      "cc": (rng.random(n) < .35).astype(int), "first_gen": (rng.random(n) < .45).astype(int),
                      "gpa_band": rng.integers(1, 5, n), "year": rng.integers(1, 5, n),
                      "prior_internship": (rng.random(n) < .15).astype(int), "prior_coding": (rng.random(n) < .45).astype(int),
                      "msi_school": (rng.random(n) < .5).astype(int)})
    motivation = rng.normal(0, 1, n) + 0.3 * d.gpa_band + 0.5 * d.prior_coding
    lo = -1.6 + (0.5 * motivation if comparison == "non_applicants" else 0.4) + 0.3 * d.gpa_band + 0.5 * d.prior_coding - 0.3 * d.cc + 0.2 * d.msi_school
    d["codepath"] = (rng.random(n) < 1 / (1 + np.exp(-lo))).astype(int)
    lo_i = -2.6 + 0.35 * motivation + 0.25 * d.gpa_band + 0.9 * d.prior_internship + 0.15 * d.year - 0.2 * d.cc
    p0 = 1 / (1 + np.exp(-lo_i))
    p1 = np.clip(p0 + TRUE_EFFECT["internship_pts"] / 100, 0, 1)
    d["internship"] = (rng.random(n) < np.where(d.codepath == 1, p1, p0)).astype(int)
    sal0 = 68000 + 4000 * motivation + 2500 * d.gpa_band + 6000 * d.prior_internship - 3000 * d.cc + rng.normal(0, 9000, n)
    d["employed_in_tech"] = (rng.random(n) < np.clip(np.where(d.codepath == 1, 0.62, 0.48) + 0.05 * motivation.clip(-2, 2), 0, 1)).astype(int)
    d["first_year_salary"] = np.where(d.employed_in_tech == 1, sal0 + TRUE_EFFECT["salary"] * d.codepath, np.nan).round(-2)
    return d


def propensity(d, cov=COVARIATES):
    X = pd.get_dummies(d[cov].astype(float), drop_first=False)
    m = LogisticRegression(C=1.0, max_iter=2000).fit(X, d.codepath)
    p = np.clip(m.predict_proba(X)[:, 1], 1e-4, 1 - 1e-4)
    return p


def match(d, p, caliper_sd=0.2, k=5):
    """k nearest non-participants per participant on the logit score, within the caliper, with
    replacement. Returns flattened (participant, comparison) pairs and a pair weight (1/matches)."""
    lg = np.log(p / (1 - p))
    t = np.where(d.codepath == 1)[0]; c = np.where(d.codepath == 0)[0]
    nn = NearestNeighbors(n_neighbors=k).fit(lg[c, None])
    dist, j = nn.kneighbors(lg[t, None])
    ok = dist <= caliper_sd * lg.std()
    has = ok.any(1)
    ti = np.repeat(t, k).reshape(len(t), k)[ok]; ci = c[j][ok]
    w = (1.0 / np.maximum(ok.sum(1), 1)).repeat(k).reshape(len(t), k)[ok] if has.any() else np.array([])
    match.weights = w
    return ti, ci, float(has.mean())


def smd(a, b):
    s = np.sqrt((a.var() + b.var()) / 2)
    return float((a.mean() - b.mean()) / s) if s > 0 else 0.0


def balance(d, t, c, cov=COVARIATES):
    T, C = d[d.codepath == 1], d[d.codepath == 0]
    w = match.weights
    rows = []
    for k in cov:
        a, b = d[k].to_numpy(float)[t], d[k].to_numpy(float)[c]
        s = np.sqrt((T[k].var() + C[k].var()) / 2)
        after = (np.average(a, weights=w) - np.average(b, weights=w)) / s if s > 0 else 0.0
        rows.append({"covariate": LABELS.get(k, k), "smd_before": smd(T[k], C[k]), "smd_after": float(after)})
    return pd.DataFrame(rows).round(3)


def att(d, t, c, outcome, w=None, cov=COVARIATES):
    """Matched difference with regression bias correction (Abadie-Imbens): each comparison
    outcome is adjusted for the small covariate gap left between it and its participant."""
    w = match.weights if w is None else w
    y = d[outcome].to_numpy(float)
    X = np.c_[np.ones(len(d)), d[cov].to_numpy(float)]
    ctrl = (d.codepath.to_numpy() == 0) & ~np.isnan(y)
    beta = np.linalg.lstsq(X[ctrl], y[ctrl], rcond=None)[0]
    yt, yc = y[t], y[c] + (X[t] - X[c]) @ beta
    ok = ~np.isnan(yt) & ~np.isnan(yc)
    return float(np.average(yt[ok] - yc[ok], weights=w[ok])) if ok.any() else np.nan


def ipw_att(d, p, outcome):
    y = d[outcome].to_numpy(float); z = d.codepath.to_numpy()
    ok = ~np.isnan(y)
    w = np.where(z == 1, 1.0, p / (1 - p))
    return float(np.average(y[ok & (z == 1)], weights=w[ok & (z == 1)]) - np.average(y[ok & (z == 0)], weights=w[ok & (z == 0)]))


def e_value(rr):
    rr = max(rr, 1 / rr)
    return float(rr + np.sqrt(rr * (rr - 1)))


def run(d, reps=300, seed=0, truth=None):
    rng = np.random.default_rng(seed)
    p = propensity(d)
    t, c, kept = match(d, p)
    w_main = match.weights
    bal = balance(d, t, c)
    outs = [("internship", "Technical internship (rate)", 100), ("first_year_salary", "First-year salary, employed in tech ($)", 1)]
    rows = []
    for o, label, scale in outs:
        naive = d.loc[d.codepath == 1, o].mean() - d.loc[d.codepath == 0, o].mean()
        est = att(d, t, c, o, w_main)
        boots = []
        n = len(d)
        for _ in range(reps):
            b = d.iloc[rng.integers(0, n, n)].reset_index(drop=True)
            pb = propensity(b); tb, cb, _ = match(b, pb)
            boots.append(att(b, tb, cb, o, match.weights))
        r = {"outcome": label, "naive_difference": naive * scale, "matched_effect": est * scale,
             # bootstrap SE with a normal interval: percentile intervals are unreliable for matching
             "ci95_low": (est - 1.96 * np.nanstd(boots, ddof=1)) * scale, "ci95_high": (est + 1.96 * np.nanstd(boots, ddof=1)) * scale,
             "ipw_effect": ipw_att(d, p, o) * scale}
        if o == "internship":
            base = np.average(d[o].to_numpy(float)[c], weights=w_main)
            r["e_value"] = e_value((base + est) / base) if base > 0 else np.nan
        if truth:
            r["true_effect"] = truth["internship_pts"] if o == "internship" else truth["salary"]
        rows.append(r)
    eff = pd.DataFrame(rows).round(2)
    summ = pd.DataFrame([{"participants": int(d.codepath.sum()), "comparison_pool": int((d.codepath == 0).sum()),
                          "participants_matched_share": kept, "max_abs_smd_before": bal.smd_before.abs().max(),
                          "max_abs_smd_after": bal.smd_after.abs().max()}]).round(3)
    return {"effects": eff, "balance": bal, "summary": summ}


def methods_note(res, demo=True):
    e, s = res["effects"], res["summary"].iloc[0]
    i, sal = e.iloc[0], e.iloc[1]
    tag = " (DEMO DATA: replace with CodePath's export before sharing)" if demo else ""
    return f"""# How much does CodePath itself add? Methods note{tag}

**Question.** Do CodePath students land more technical internships and higher first-year salaries
than similar students who did not take CodePath?

**Comparison group.** {int(s.comparison_pool):,} applicants who did not take CodePath (for example, waitlisted),
compared with {int(s.participants):,} participants.

**Method.** Propensity score matching. A logistic model estimates each student's chance of taking CodePath
from what was known before they applied ({", ".join(LABELS[c].lower() for c in COVARIATES)}). Each participant
is compared with its 5 most similar non-participants (nearest neighbors within 0.2 SD of the logit score).
{s.participants_matched_share:.0%} of participants found a match. After matching, every covariate's
standardized difference is at most {s.max_abs_smd_after:.2f} (before: up to {s.max_abs_smd_before:.2f}; under 0.1 is balanced).

**Results.**
- Internship rate: **+{i.matched_effect:.1f} points** (95% CI {i.ci95_low:.1f} to {i.ci95_high:.1f}). The raw
  difference was +{i.naive_difference:.1f} points, so about {max(0, i.naive_difference - i.matched_effect):.1f} points
  of the raw gap came from who signs up, not from CodePath. An inverse-probability-weighted check gives +{i.ipw_effect:.1f}.
- First-year salary (students employed in tech): **+${sal.matched_effect:,.0f}** (95% CI ${sal.ci95_low:,.0f} to ${sal.ci95_high:,.0f}).

**How robust.** E-value {i.e_value:.2f}: an unmeasured factor (such as motivation) would need to raise both
the chance of joining CodePath and the chance of an internship by a factor of {i.e_value:.2f} each, beyond everything
measured, to explain the internship effect away.

**Limits.** Matching only removes differences in what was measured. The salary comparison only covers
students who got a tech job, and CodePath also changes who gets one, so read it as "pay among those hired",
not the full effect on earnings. A waitlist comparison is the strongest
available design short of a lottery; if CodePath ever has more qualified applicants than seats, a random
admission lottery among them would give a fully causal answer.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true"); ap.add_argument("--outcomes")
    ap.add_argument("--reps", type=int, default=300); ap.add_argument("--out", default="data/impact/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.outcomes:
        import validate
        try:
            d = validate.outcomes(a.outcomes, COVARIATES)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        res, prefix, demo = run(d, a.reps), "", False
    else:
        d = demo_outcomes(comparison="waitlisted")
        res, prefix, demo = run(d, a.reps, truth=TRUE_EFFECT), "demo_", True
        # Same method, weaker comparison group: shows why the waitlist matters
        alt = run(demo_outcomes(comparison="non_applicants"), a.reps // 2, truth=TRUE_EFFECT)
        res["design_comparison"] = pd.concat([
            res["effects"].assign(comparison_group="Waitlisted applicants (recommended)"),
            alt["effects"].assign(comparison_group="Similar students who never applied")])[
            ["comparison_group", "outcome", "naive_difference", "matched_effect", "ci95_low", "ci95_high", "true_effect"]]
    for k, v in res.items():
        v.to_csv(out / f"{prefix}{k}.csv", index=False)
    (out / f"{prefix}methods_note.md").write_text(methods_note(res, demo))
    print(res["effects"].to_string(index=False)); print(res["balance"].to_string(index=False))


if __name__ == "__main__":
    main()
