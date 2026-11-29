"""
Course Completion Early Warning: spot students likely to stop before they do, and test what keeps them.

CodePath reports job attainment rises about five points with each additional course a student
completes, so every mid-course dropout is a lost outcome. This module:

  1. Turns anonymized weekly course activity (assignment submitted, live session attended, office
     hours used) into one row per student-week.
  2. Survival analysis: Kaplan-Meier curves show *when* students stop (overall and by group), and a
     discrete-time hazard model (logistic regression on student-weeks) estimates each active
     student's chance of stopping next week from what they did this week.
  3. Weekly risk list for instructors and TAs: the students most likely to stop, with the reason in
     plain words ("missed this week's assignment, no office hours yet").
  4. Support test: flagged students are randomly given a TA check-in, a deadline extension, a study
     group, or nothing, and the readout compares how many are still in the course two weeks later.

--demo simulates two cohorts (train on the first, check on the second) with a known week-3 stall
and known support effects. Real input: templates/course_activity_template.csv (hashed IDs only).

Usage
  python3 early_warning.py --demo --out data/early_warning/
  python3 early_warning.py --activity course_activity.csv --week 3 --out data/early_warning/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

WEEKS = 10
STATIC = ["cc", "first_gen", "works_20plus", "prior_coding"]
DYN = ["missed_assignment", "missed_session", "office_hours", "missed_streak"]
SUPPORT = {"none": 0.0, "ta_checkin": -0.7, "deadline_extension": -0.35, "study_group": -0.15}
REASONS = {"missed_assignment": "missed this week's assignment", "missed_session": "missed this week's live session",
           "missed_streak": "has missed work two weeks running", "works_20plus": "works 20+ hours a week",
           "first_gen": "first-generation student", "cc": "community college student",
           "no_office_hours": "hasn't used office hours", "early_weeks": "weeks 3-4 are when most students stall"}


# ---------------------------------------------------------------- demo data
def demo_cohort(n=2000, seed=0, support_pilot=False, flag_threshold=None, model=None):
    rng = np.random.default_rng(seed)
    st = pd.DataFrame({"student_id": [f"s{seed}_{i:05d}" for i in range(n)],
                       "cc": (rng.random(n) < .4).astype(int), "first_gen": (rng.random(n) < .45).astype(int),
                       "works_20plus": (rng.random(n) < .35).astype(int), "prior_coding": (rng.random(n) < .4).astype(int)})
    eng = rng.normal(0, 1, n) + 0.4 * st.prior_coding - 0.3 * st.works_20plus
    active = np.ones(n, bool)
    streak = np.zeros(n)
    rows = []
    support = np.array(["none"] * n, dtype=object)
    support_until = np.zeros(n)
    for w in range(1, WEEKS + 1):
        load = 0.6 if w in (3, 4) else 0.0
        p_sub = 1 / (1 + np.exp(-(1.4 + 0.9 * eng - load - 0.4 * st.works_20plus)))
        sub = rng.random(n) < p_sub
        att = rng.random(n) < 1 / (1 + np.exp(-(1.1 + 0.8 * eng - 0.3 * st.works_20plus)))
        oh = rng.random(n) < 1 / (1 + np.exp(-(-1.3 + 0.5 * eng + 0.3 * st.first_gen)))
        streak = np.where(sub, 0, streak + 1)
        h_lo = (-4.0 + {3: 1.0, 4: 0.6}.get(w, 0) + 1.2 * ~sub + 0.6 * ~att - 0.6 * oh + 0.8 * (streak >= 2)
                + 0.4 * st.works_20plus + 0.25 * st.first_gen - 0.4 * st.prior_coding - 0.3 * eng)
        h_lo = h_lo + np.where(support_until >= w, np.vectorize(SUPPORT.get)(support), 0.0)
        drop_next = rng.random(n) < 1 / (1 + np.exp(-h_lo))
        for i in np.where(active)[0]:
            rows.append((st.student_id[i], w, int(~sub[i]), int(~att[i]), int(oh[i]), int(streak[i] >= 2),
                         int(drop_next[i] and w < WEEKS)))
        # support pilot: at the end of week 3, flag the riskiest active students, randomize support
        if support_pilot and w == 3:
            cur = pd.DataFrame(rows[-int(active.sum()):], columns=["student_id", "week", *DYN, "dropped_next"])
            cur = cur.merge(st, on="student_id")
            risk = predict(model, cur)
            flagged = cur.student_id[risk >= flag_threshold].to_numpy()
            idx = st.index[st.student_id.isin(flagged)].to_numpy()
            support[idx] = rng.choice(list(SUPPORT), len(idx))
            support_until[idx] = w + 2
        active &= ~drop_next
    act = pd.DataFrame(rows, columns=["student_id", "week", *DYN, "dropped_next"])
    return act.merge(st, on="student_id"), pd.Series(support, index=st.student_id, name="support")


# ---------------------------------------------------------------- model
def design(df):
    X = df[DYN + STATIC].astype(float).copy()
    for w in range(2, WEEKS):
        X[f"week_{w}"] = (df.week == w).astype(float)
    return X


def fit(df):
    X = design(df)
    m = LogisticRegression(C=1.0, max_iter=3000).fit(X, df.dropped_next)
    m.columns_ = list(X.columns)
    return m


def predict(m, df):
    return m.predict_proba(design(df)[m.columns_])[:, 1]


def kaplan_meier(df, group=None):
    """Share still in the course at the start of each week (no censoring before course end)."""
    out = []
    groups = [("All students", df)] if group is None else [(f"{group}={v}", g) for v, g in df.groupby(group)]
    for name, g in groups:
        s = 1.0
        out.append({"group": name, "week": 1, "still_enrolled": 1.0})
        for w in range(1, WEEKS):
            at = g[g.week == w]
            d = at.dropped_next.sum()
            s *= 1 - d / max(len(at), 1)
            out.append({"group": name, "week": w + 1, "still_enrolled": s})
    return pd.DataFrame(out)


def reasons(m, row):
    coef = dict(zip(m.columns_, m.coef_[0]))
    c = []
    for f in ["missed_assignment", "missed_session", "missed_streak", "works_20plus", "first_gen", "cc"]:
        if row[f] and coef.get(f, 0) > 0:
            c.append((coef[f], REASONS[f]))
    if not row["office_hours"] and coef.get("office_hours", 0) < 0:
        c.append((-coef["office_hours"] * 0.5, REASONS["no_office_hours"]))
    if row["week"] in (2, 3) and coef.get(f"week_{row['week']}", 0) > 0:
        c.append((coef[f"week_{row['week']}"], REASONS["early_weeks"]))
    return "; ".join(t for _, t in sorted(c, reverse=True)[:3]) or "no single strong signal"


def risk_list(m, df, week, top_share=0.10):
    cur = df[df.week == week].copy()
    cur["risk_next_week"] = predict(m, cur)
    cut = cur.risk_next_week.quantile(1 - top_share)
    flagged = cur[cur.risk_next_week >= cut].sort_values("risk_next_week", ascending=False)
    flagged["why"] = [reasons(m, r) for r in flagged.to_dict("records")]
    return flagged[["student_id", "week", "risk_next_week", "why"]].round(3), float(cut)


def checks(m, test):
    p = predict(m, test)
    y = test.dropped_next.to_numpy()
    dec = pd.qcut(p, 10, labels=False, duplicates="drop")
    cal = pd.DataFrame({"decile": dec, "predicted": p, "actual": y}).groupby("decile").mean()
    top = p >= np.quantile(p, 0.9)
    return pd.DataFrame([{"auc_next_week_dropout": roc_auc_score(y, p),
                          "share_of_dropouts_in_top10pct_flagged": y[top].sum() / max(y.sum(), 1),
                          "dropout_rate_flagged": y[top].mean(), "dropout_rate_everyone": y.mean(),
                          "calibration_max_gap_pts": float((cal.predicted - cal.actual).abs().max() * 100)}]), cal.reset_index()


def support_readout(act, support, pilot_ids):
    """Among students flagged at the end of week 3 and randomly given a kind of support:
    share still in the course at week 6, compared with flagged students who got nothing."""
    last = act.groupby("student_id").week.max()
    stayed6 = last >= 6
    pilot = support.loc[pilot_ids]
    base = stayed6.loc[pilot[pilot == "none"].index]
    rows = []
    for k in SUPPORT:
        g = stayed6.loc[pilot[pilot == k].index]
        diff = g.mean() - base.mean()
        se = np.sqrt(g.mean() * (1 - g.mean()) / max(len(g), 1) + base.mean() * (1 - base.mean()) / max(len(base), 1))
        rows.append({"support": k, "students": len(g), "still_enrolled_week6": g.mean(),
                     "vs_nothing_pts": 100 * diff, "ci95_low_pts": 100 * (diff - 1.96 * se),
                     "ci95_high_pts": 100 * (diff + 1.96 * se)})
    return pd.DataFrame(rows).round(3)


def run_demo(out):
    train, _ = demo_cohort(4000, seed=1)
    m = fit(train)
    test, _ = demo_cohort(2000, seed=2)
    chk, cal = checks(m, test)
    km = pd.concat([kaplan_meier(test), kaplan_meier(test, "works_20plus"), kaplan_meier(test, "first_gen")])
    rl, cut = risk_list(m, test, week=3)
    hz = test.groupby("week").dropped_next.mean().rename("dropout_rate_next_week").reset_index()
    # support pilot cohort
    pilot, support = demo_cohort(6000, seed=3, support_pilot=True, flag_threshold=cut, model=m)
    w3 = pilot[pilot.week == 3]
    pid = w3.student_id[predict(m, w3) >= cut].to_numpy()
    sup = support_readout(pilot, support, pid)
    coef = pd.DataFrame({"feature": m.columns_, "odds_ratio": np.exp(m.coef_[0])}).round(3)
    res = {"model_check": chk.round(3), "calibration": cal.round(4), "km": km.round(4), "risk_list_week3": rl,
           "hazard_by_week": hz.round(4), "support_test": sup, "odds_ratios": coef}
    for k, v in res.items():
        v.to_csv(out / f"demo_{k}.csv", index=False)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true"); ap.add_argument("--activity")
    ap.add_argument("--week", type=int, default=3); ap.add_argument("--out", default="data/early_warning/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.activity:
        import validate
        try:
            df = validate.course_activity(a.activity)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        hist = df[df.week < a.week]
        m = fit(hist if hist.dropped_next.sum() >= 20 else df)
        rl, _ = risk_list(m, df, a.week)
        rl.to_csv(out / f"risk_list_week{a.week}.csv", index=False)
        kaplan_meier(df).to_csv(out / "km.csv", index=False)
        print(rl.head(20).to_string(index=False))
        return
    res = run_demo(out)
    for k in ("model_check", "support_test", "hazard_by_week"):
        print(res[k].to_string(index=False))
    print(res["risk_list_week3"].head(8).to_string(index=False))


if __name__ == "__main__":
    main()
