"""
Uplift-targeted reminders (Phase 3, step 2): send each reminder only to applicants it actually helps.

Sending reminders to everyone "at risk" wastes effort. Some applicants finish anyway (sure things),
some quit no matter what (lost causes), and some are put off by one more email (sleeping dogs).
Only persuadables are helped. Finding them is a causal question, so it needs a randomized pilot:

  1. Pilot: for one cycle, assign in-progress applicants at random to no reminder, a general
     reminder, or a targeted one (GitHub setup help / "it's free and 5 hours a week").
  2. Uplift models estimate, per applicant, how much each reminder raises the chance of finishing:
     T-learner (one model per arm) and X-learner (imputed effects, better when effects are small).
  3. Policy: give each applicant the reminder with the largest predicted lift, or none if no
     reminder helps by more than a small cost (email fatigue).
  4. Off-policy evaluation estimates what that policy would achieve, before switching it on,
     using the pilot's known random assignment (inverse propensity and doubly-robust estimators).
  5. Qini curves show how well each model ranks applicants by true lift.

--demo simulates 9,000 applicants whose true reminder effects are known, so every step is checked
against the truth. With a real pilot, pass --pilot pilot.csv (templates/uplift_pilot_template.csv).

Usage
  python3 uplift_nudges.py --demo --out data/phase3/
  python3 uplift_nudges.py --pilot pilot.csv --out data/phase3/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression

ARMS = ["none", "general", "targeted"]
FEATURES = ["stuck_github", "stuck_assessment", "stuck_prework", "days_stuck", "cc", "first_gen",
            "emails_opened", "emails_received", "handheld_device", "src_partner_school", "src_social", "src_search"]


# ---------------------------------------------------------------- demo data with known truth
def demo_pilot(n=20000, seed=0):
    rng = np.random.default_rng(seed)
    step = rng.choice(["github", "assessment", "prework"], n, p=[.4, .35, .25])
    src = rng.choice(["partner_school", "social", "search", "other"], n, p=[.3, .35, .2, .15])
    X = pd.DataFrame({
        "applicant_id": [f"a{i:05d}" for i in range(n)],
        "stuck_github": (step == "github").astype(int), "stuck_assessment": (step == "assessment").astype(int),
        "stuck_prework": (step == "prework").astype(int),
        "days_stuck": rng.integers(1, 30, n), "cc": (rng.random(n) < .4).astype(int),
        "first_gen": (rng.random(n) < .45).astype(int), "emails_opened": rng.poisson(1.5, n).clip(0, 6),
        "emails_received": rng.integers(0, 7, n), "handheld_device": (rng.random(n) < .6).astype(int),
        "src_partner_school": (src == "partner_school").astype(int), "src_social": (src == "social").astype(int),
        "src_search": (src == "search").astype(int)})
    lo = -0.4 + 0.35 * np.minimum(X.emails_opened, 3) - 0.06 * X.days_stuck + 0.4 * X.src_partner_school \
        - 0.25 * X.handheld_device - 0.3 * X.stuck_prework
    base = 1 / (1 + np.exp(-lo))
    engaged = (X.emails_opened >= 1) & (X.days_stuck.between(2, 16))
    fatigued = X.emails_received >= 5
    tau_g = np.where(engaged, 0.06, 0.005) * (1 - base) - np.where(fatigued, 0.05, 0)
    tau_t = (np.where(X.stuck_github.astype(bool) & ((X.cc + X.first_gen) > 0), 0.20,
                      np.where(X.stuck_github.astype(bool), 0.07,
                               np.where(X.stuck_assessment.astype(bool) & (X.first_gen == 1), 0.08, 0.01)))
             * np.where(X.emails_opened == 0, 0.4, 1.0) * (1 - base) - np.where(fatigued, 0.06, 0))
    arm = rng.integers(0, 3, n)
    p = np.clip(np.c_[base, base + tau_g, base + tau_t], 0.001, 0.999)
    y = (rng.random(n) < p[np.arange(n), arm]).astype(int)
    X["arm"] = np.array(ARMS)[arm]; X["finished"] = y
    truth = pd.DataFrame({"p_none": p[:, 0], "p_general": p[:, 1], "p_targeted": p[:, 2]})
    return X, truth


# ---------------------------------------------------------------- models
def _clf():
    return HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_depth=3,
                                          min_samples_leaf=150, l2_regularization=5.0, random_state=0)


def _reg():
    return HistGradientBoostingRegressor(max_iter=80, learning_rate=0.05, max_depth=3,
                                         min_samples_leaf=200, l2_regularization=5.0, random_state=0)


def s_learner_logit(df, feats, X):
    """One logistic model with arm x feature interactions: simple, stable, easy to explain."""
    def design(F, arm):
        F = F[feats].to_numpy(float)
        cols = [F]
        for a in ARMS[1:]:
            ind = (np.asarray(arm) == a).astype(float)[:, None]
            cols += [ind, ind * F]
        return np.hstack(cols)
    mu, sd = df[feats].mean(), df[feats].std().replace(0, 1)
    Z = (df[feats] - mu) / sd
    m = LogisticRegression(C=0.5, max_iter=2000).fit(design(Z, df.arm), df.finished)
    Zx = (X[feats] - mu) / sd
    p = {a: m.predict_proba(design(Zx, [a] * len(Zx)))[:, 1] for a in ARMS}
    return pd.DataFrame({a: p[a] - p["none"] for a in ARMS[1:]})


def fit_outcome_models(df, feats):
    return {a: _clf().fit(df.loc[df.arm == a, feats], df.loc[df.arm == a, "finished"]) for a in ARMS}


def t_learner(models, X):
    p = {a: models[a].predict_proba(X)[:, 1] for a in ARMS}
    return pd.DataFrame({a: p[a] - p["none"] for a in ARMS[1:]}), p


def x_learner(df, feats, models, X, prop=1 / 3):
    out = {}
    c = df[df.arm == "none"]
    for a in ARMS[1:]:
        t = df[df.arm == a]
        d1 = t.finished - models["none"].predict_proba(t[feats])[:, 1]
        d0 = models[a].predict_proba(c[feats])[:, 1] - c.finished
        m1, m0 = _reg().fit(t[feats], d1), _reg().fit(c[feats], d0)
        g = len(t) / (len(t) + len(c))                       # share treated among (arm, control)
        out[a] = (1 - g) * m1.predict(X) + g * m0.predict(X)
    return pd.DataFrame(out)


def policy(uplift: pd.DataFrame, cost=0.01):
    best = uplift.idxmax(axis=1)
    return np.where(uplift.max(axis=1) > cost, best, "none")


# ---------------------------------------------------------------- evaluation
def off_policy_value(test, pi, mu_hat, prop=1 / 3):
    """Expected finish rate if policy pi had been used. IPW and doubly-robust, from the random pilot."""
    match = (test.arm.values == pi)
    y = test.finished.values
    ipw = np.mean(match * y / prop)
    mu_pi = np.choose(pd.Categorical(pi, categories=ARMS).codes, [mu_hat[a] for a in ARMS])
    mu_a = np.choose(pd.Categorical(test.arm, categories=ARMS).codes, [mu_hat[a] for a in ARMS])
    dr_terms = mu_pi + match / prop * (y - mu_a)
    return ipw, dr_terms.mean(), dr_terms.std(ddof=1) / np.sqrt(len(y))


def qini(test, score, arm):
    """Qini curve for one arm vs no reminder, applicants sorted by predicted lift (highest first)."""
    d = test[test.arm.isin(["none", arm])].assign(s=score[test.arm.isin(["none", arm]).values]).sort_values("s", ascending=False)
    t = (d.arm == arm).values; y = d.finished.values
    nt, nc = np.cumsum(t), np.cumsum(~t)
    yt, yc = np.cumsum(y * t), np.cumsum(y * ~t)
    q = yt - np.divide(yc * nt, nc, out=np.zeros_like(yc, float), where=nc > 0)
    frac = np.arange(1, len(d) + 1) / len(d)
    return frac, q


def qini_summary(frac, q, n_test, share=0.3):
    """Extra finishers from reminding the top 30% by predicted lift vs a random 30%, per 1,000 applicants
    in that arm's comparison, plus the normalized area between the curve and random targeting."""
    i = int(np.searchsorted(frac, share))
    scale = 1000 / len(frac)
    return {"extra_finishers_top30_per_1000": float(q[i] * scale),
            "extra_finishers_random30_per_1000": float(share * q[-1] * scale),
            "qini_area": float(np.trapezoid(q - frac * q[-1], frac) * scale)}


def run(df, truth=None, feats=FEATURES, cost=0.01, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(df)); half = len(df) // 2
    train, test = df.iloc[idx[:half]].reset_index(drop=True), df.iloc[idx[half:]].reset_index(drop=True)
    tru = truth.iloc[idx[half:]].reset_index(drop=True) if truth is not None else None
    models = fit_outcome_models(train, feats)
    up_t, mu_hat = t_learner(models, test[feats])
    up_x = x_learner(train, feats, models, test[feats])
    up_s = s_learner_logit(train, feats, test)
    # "usual fix": predicted-risk targeting — targeted reminder to the 50% least likely to finish
    risk = mu_hat["none"]
    risk_pi = np.where(risk < np.median(risk), "targeted", "none")
    pols = {"No reminders": np.full(len(test), "none"), "General reminder to everyone": np.full(len(test), "general"),
            "Targeted reminder to everyone": np.full(len(test), "targeted"),
            "Targeted to the 50% most at risk (usual fix)": risk_pi,
            "Uplift policy (T-learner)": policy(up_t, cost), "Uplift policy (X-learner)": policy(up_x, cost),
            "Uplift policy (logistic with interactions)": policy(up_s, cost)}
    if tru is not None:
        true_up = pd.DataFrame({a: tru[f"p_{a}"] - tru["p_none"] for a in ARMS[1:]})
        pols["Oracle (true effects, not knowable)"] = policy(true_up, cost)
    rows = []
    for name, pi in pols.items():
        ipw, dr, se = off_policy_value(test, pi, mu_hat)
        emails = int((pi != "none").sum())
        r = {"policy": name, "reminders_sent_per_1000": round(1000 * emails / len(test)),
             "finish_rate_dr": dr, "ci95_low": dr - 1.96 * se, "ci95_high": dr + 1.96 * se, "finish_rate_ipw": ipw}
        if tru is not None:
            codes = pd.Categorical(pi, categories=ARMS).codes
            r["finish_rate_true"] = float(np.choose(codes, [tru[f"p_{a}"] for a in ARMS]).mean())
        rows.append(r)
    pol = pd.DataFrame(rows)
    none_rate = pol.loc[pol.policy == "No reminders"]
    col = "finish_rate_true" if tru is not None else "finish_rate_dr"
    base = float(none_rate[col].iloc[0])
    pol["extra_finishers_per_1000"] = (pol[col] - base) * 1000
    pol["extra_finishers_per_1000_reminders"] = np.where(pol.reminders_sent_per_1000 > 0,
                                                         pol.extra_finishers_per_1000 / pol.reminders_sent_per_1000 * 1000, 0)
    # Qini
    curves, coefs = [], []
    for arm in ARMS[1:]:
        for mname, up in [("T-learner", up_t), ("X-learner", up_x), ("Logistic with interactions", up_s)]:
            f, q = qini(test, up[arm].values, arm)
            coefs.append({"arm": arm, "model": mname, **qini_summary(f, q, len(test))})
            pick = np.linspace(0, len(f) - 1, 21).astype(int)
            curves += [{"arm": arm, "model": mname, "share_targeted": float(f[i]), "extra_finishers": float(q[i])} for i in pick]
        if tru is not None:
            f, q = qini(test, (tru[f"p_{arm}"] - tru["p_none"]).values, arm)
            coefs.append({"arm": arm, "model": "True effects", **qini_summary(f, q, len(test))})
    res = {"policies": pol.round(4), "qini": pd.DataFrame(coefs).round(3), "qini_curve": pd.DataFrame(curves)}
    if tru is not None:
        true_up = pd.DataFrame({a: tru[f"p_{a}"] - tru["p_none"] for a in ARMS[1:]})
        base_p = tru.p_none
        best = true_up.max(axis=1)
        seg = np.select([best < -0.01, best > 0.03, base_p > 0.6], ["Sleeping dog (a reminder hurts)", "Persuadable",
                                                                    "Sure thing (finishes anyway)"], "Lost cause / little effect")
        res["segments"] = pd.Series(seg).value_counts(normalize=True).rename("share").round(3).rename_axis("segment").reset_index()
        res["effect_recovery"] = pd.DataFrame([
            {"arm": a, "model": m, "corr_with_true_effect": float(np.corrcoef(u[a], true_up[a])[0, 1]),
             "mean_abs_error_pts": float(np.abs(u[a] - true_up[a]).mean() * 100)}
            for a in ARMS[1:] for m, u in [("T-learner", up_t), ("X-learner", up_x), ("Logistic with interactions", up_s)]]).round(3)
    # who gets what under the chosen policy (for the playbook): the one with the best estimated value
    up_policies = {"Uplift policy (T-learner)": up_t, "Uplift policy (X-learner)": up_x,
                   "Uplift policy (logistic with interactions)": up_s}
    chosen = pol[pol.policy.isin(up_policies)].sort_values("finish_rate_dr").policy.iloc[-1]
    pol["recommended"] = pol.policy == chosen
    res["policies"] = pol.round(4)
    pi = policy(up_policies[chosen], cost)
    res["assignment"] = (test.assign(reminder=pi).groupby("reminder")
                         .agg(applicants=("applicant_id", "size"), share_stuck_github=("stuck_github", "mean"),
                              share_first_gen=("first_gen", "mean"), avg_emails_received=("emails_received", "mean"))
                         .reset_index().round(3))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true"); ap.add_argument("--pilot")
    ap.add_argument("--cost", type=float, default=0.01, help="minimum lift (0-1) worth one more email")
    ap.add_argument("--out", default="data/phase3/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.pilot:
        import validate
        try:
            df, feats = validate.uplift_pilot(a.pilot)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        res, prefix = run(df, None, feats, a.cost), "uplift_"
    else:
        df, truth = demo_pilot()
        res, prefix = run(df, truth, FEATURES, a.cost), "demo_uplift_"
    for k, v in res.items():
        v.to_csv(out / f"{prefix}{k}.csv", index=False)
    print(res["policies"].to_string(index=False)); print(res["qini"].to_string(index=False))
    for k in ("segments", "effect_recovery"):
        if k in res:
            print(res[k].to_string(index=False))


if __name__ == "__main__":
    main()
