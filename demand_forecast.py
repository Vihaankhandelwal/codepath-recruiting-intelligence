"""
Demand Forecast: applications and enrollments per course and region for the next terms, and the
seats, sections and TAs they imply.

  1. History: applications by term (Fall / Spring / Summer), course and region, plus known drivers
     (partner schools signed per region).
  2. Model: log applications = series level + series trend + term-of-year effect + partner effect.
     Levels and trends are per course x region; trends are shrunk toward the shared trend (ridge),
     so a new course with three terms of history borrows from the others instead of extrapolating
     wildly.
  3. Hierarchy: forecasts are made for every course x region, for each course, each region and the
     total, then reconciled (OLS reconciliation) so the pieces add up to the total.
  4. Ranges: low / likely / high (80% interval) from simulated future errors, not one number.
  5. Staffing: enrollments = applications x yield; sections of 30; one TA per 25 students.
  6. Back-test: refit without the last three terms and compare with a seasonal naive forecast
     ("same term last year").

--demo simulates 16 terms of history for 4 courses x 4 regions (one course launched recently)
with known growth. Real input: templates/demand_history_template.csv (counts only).

Usage
  python3 demand_forecast.py --demo --out data/forecast/
  python3 demand_forecast.py --history demand_history.csv --plan partner_plan.csv --out data/forecast/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

TERMS = ["Spring", "Summer", "Fall"]
COURSES = ["Intro to Software Engineering", "Technical Interview Prep", "Cybersecurity", "Applied AI Engineering"]
REGIONS = ["West", "South", "Northeast", "Midwest"]
YIELD = {"Intro to Software Engineering": 0.45, "Technical Interview Prep": 0.40, "Cybersecurity": 0.42,
         "Applied AI Engineering": 0.38}
SECTION_SIZE, STUDENTS_PER_TA = 30, 25


def term_index(term):
    y, t = term.split("-")
    return int(y) * 3 + TERMS.index(t)


def term_name(i):
    return f"{i // 3}-{TERMS[i % 3]}"


# ---------------------------------------------------------------- demo
def demo_history(seed=0, start="2021-Fall", n_terms=16):
    rng = np.random.default_rng(seed)
    s0 = term_index(start)
    rows = []
    level = {"Intro to Software Engineering": 5.6, "Technical Interview Prep": 5.3, "Cybersecurity": 4.6,
             "Applied AI Engineering": 5.0}
    trend = {"Intro to Software Engineering": 0.035, "Technical Interview Prep": 0.03, "Cybersecurity": 0.05,
             "Applied AI Engineering": 0.09}
    reg = {"West": 0.3, "South": 0.2, "Northeast": 0.0, "Midwest": -0.4}
    season = {"Fall": 0.25, "Spring": 0.0, "Summer": -0.55}
    partners = {r: 8 + 4 * i for i, r in enumerate(REGIONS)}
    for k in range(n_terms):
        ti = s0 + k
        for r in REGIONS:
            partners[r] += rng.poisson(0.7)
        for c in COURSES:
            if c == "Applied AI Engineering" and k < n_terms - 4:
                continue  # launched recently
            for r in REGIONS:
                lam = np.exp(level[c] + reg[r] + trend[c] * k + season[TERMS[ti % 3]] + 0.25 * np.log(partners[r] / 10)
                             + rng.normal(0, 0.07))
                a = rng.poisson(lam)
                rows.append({"term": term_name(ti), "course": c, "region": r, "applications": int(a),
                             "enrollments": int(rng.binomial(a, YIELD[c])), "partner_schools": partners[r]})
    hist = pd.DataFrame(rows)
    last = s0 + n_terms - 1
    plan = pd.DataFrame([{"term": term_name(last + h), "region": r, "partner_schools": partners[r] + 2 * h}
                         for h in (1, 2, 3) for r in REGIONS])
    return hist, plan


# ---------------------------------------------------------------- model
def _design(df, series, t0, lam_cols=None):
    n = len(df)
    sidx = df.series.map({s: i for i, s in enumerate(series)}).to_numpy()
    S = len(series)
    t = (df.ti.to_numpy() - t0) / 3.0                      # years
    cols = [np.eye(S)[sidx]]                               # level per series
    cols.append(t[:, None])                                # shared trend
    cols.append(np.eye(S)[sidx] * t[:, None])              # series trend deviation (ridge)
    cols.append(np.c_[(df.ti % 3 == 1), (df.ti % 3 == 2)].astype(float))  # Summer, Fall vs Spring
    cols.append(np.log(df.partner_schools.to_numpy(float) / 10)[:, None])
    X = np.hstack(cols)
    pen = np.r_[np.zeros(S), 0.0, np.full(S, 1.0), 0, 0, 0]  # ridge only on trend deviations
    return X, pen


def fit(hist, ridge=3.0):
    d = hist.assign(ti=hist.term.map(term_index), series=hist.course + " | " + hist.region)
    series = sorted(d.series.unique())
    t0 = d.ti.min()
    X, pen = _design(d, series, t0)
    y = np.log(d.applications.to_numpy(float) + 1)
    A = X.T @ X + ridge * np.diag(pen)
    beta = np.linalg.solve(A, X.T @ y)
    res = y - X @ beta
    sd = pd.Series(res, index=d.series).groupby(level=0).std().reindex(series).fillna(res.std()).clip(lower=0.04)
    return {"beta": beta, "series": series, "t0": t0, "sd": sd, "resid_sd": float(res.std())}


def forecast(m, plan, horizon_terms, sims=2000, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for term in horizon_terms:
        ti = term_index(term)
        for s in m["series"]:
            c, r = s.split(" | ")
            ps = plan.loc[(plan.term == term) & (plan.region == r), "partner_schools"]
            rows.append({"term": term, "course": c, "region": r, "series": s, "ti": ti,
                         "partner_schools": float(ps.iloc[0]) if len(ps) else np.nan})
    f = pd.DataFrame(rows)
    f["partner_schools"] = f.partner_schools.fillna(f.groupby("region").partner_schools.transform("max")).fillna(10)
    X, _ = _design(f, m["series"], m["t0"])
    mu = X @ m["beta"]
    h = (f.ti - f.ti.min() + 1).to_numpy()
    sd = f.series.map(m["sd"]).to_numpy() * np.sqrt(1 + 0.25 * h)
    E = rng.normal(size=(sims, len(f))) * sd
    common = rng.normal(size=(sims, 1)) * 0.04 * np.sqrt(h)  # shared shock (e.g. a strong hiring year)
    draws = np.exp(mu + E + common) - 1
    f["likely"] = np.median(draws, 0)
    f.attrs["draws"] = draws
    return f


def reconcile(f):
    """OLS reconciliation over total / course / region / course x region, per term.
    Base forecasts for aggregates are the sums of median draws plus their own (independent) median;
    projection makes every level add up."""
    out = []
    draws = f.attrs["draws"]
    for term, g in f.groupby("term", sort=False):
        idx = g.index.to_numpy()
        bottom = g.likely.to_numpy()
        keys = list(zip(g.course, g.region))
        courses, regions = sorted(set(g.course)), sorted(set(g.region))
        S = [np.ones(len(keys))] + [np.array([k[0] == c for k in keys], float) for c in courses] \
            + [np.array([k[1] == r for k in keys], float) for r in regions] + list(np.eye(len(keys)))
        S = np.array(S)
        agg_med = np.median(draws[:, idx] @ S.T, 0)          # each aggregate's own median forecast
        base = agg_med
        P = np.linalg.solve(S.T @ S, S.T)
        rec_bottom = P @ base
        D = draws[:, idx] @ S.T                                # simulated aggregates for ranges
        names = ["Total"] + [f"Course: {c}" for c in courses] + [f"Region: {r}" for r in regions] + \
                [f"{c} | {r}" for c, r in keys]
        rec = S @ rec_bottom
        for i, n in enumerate(names):
            out.append({"term": term, "level": n, "likely": rec[i], "low80": np.quantile(D[:, i], .1) * rec[i] / max(base[i], 1e-9),
                        "high80": np.quantile(D[:, i], .9) * rec[i] / max(base[i], 1e-9)})
    return pd.DataFrame(out)


def staffing(rec):
    rows = []
    for _, r in rec[rec.level.str.startswith("Course: ")].iterrows():
        c = r.level.replace("Course: ", "")
        for case in ("low80", "likely", "high80"):
            e = round(r[case] * YIELD[c])
            rows.append({"term": r.term, "course": c, "case": {"low80": "low", "likely": "likely", "high80": "high"}[case],
                         "applications": round(r[case]), "enrollments": round(e),
                         "sections": int(np.ceil(e / SECTION_SIZE)), "tas": int(np.ceil(e / STUDENTS_PER_TA))})
    return pd.DataFrame(rows)


def backtest(hist, holdout=3):
    ti = hist.term.map(term_index)
    last = ti.max()
    train, test = hist[ti <= last - holdout], hist[ti > last - holdout]
    if train.empty or test.empty:
        return pd.DataFrame()
    m = fit(train)
    plan = test.groupby(["term", "region"]).partner_schools.max().reset_index()
    terms = sorted(test.term.unique(), key=term_index)
    f = forecast(m, plan, terms)
    f = f.merge(test[["term", "course", "region", "applications"]], on=["term", "course", "region"], how="inner")
    tt = hist.assign(ti=ti)
    naive = []
    for r in f.itertuples():
        prev = tt[(tt.course == r.course) & (tt.region == r.region) & (tt.ti == term_index(r.term) - 3)]
        naive.append(prev.applications.iloc[0] if len(prev) else np.nan)
    f["naive"] = naive
    rows = []
    for lvl, keys in [("Course x region", ["term", "course", "region"]), ("Course", ["term", "course"]), ("Total", ["term"])]:
        g = f.groupby(keys)[["likely", "naive", "applications"]].sum(min_count=1).dropna()
        rows.append({"level": lvl, "mape_model": float((np.abs(g.likely - g.applications) / g.applications).mean()),
                     "mape_same_term_last_year": float((np.abs(g.naive - g.applications) / g.applications).mean())})
    return pd.DataFrame(rows).round(4)


def run(hist, plan, out, horizon=3):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    m = fit(hist)
    last = hist.term.map(term_index).max()
    terms = [term_name(last + h) for h in range(1, horizon + 1)]
    lastp = hist.assign(ti=hist.term.map(term_index)).sort_values("ti").groupby("region").partner_schools.last()
    fill = pd.DataFrame([{"term": t, "region": r, "partner_schools": v} for t in terms for r, v in lastp.items()])
    plan = pd.concat([plan, fill]).drop_duplicates(["term", "region"], keep="first")
    f = forecast(m, plan, terms)
    rec = reconcile(f)
    st = staffing(rec)
    bt = backtest(hist)
    hist_tot = hist.groupby("term").applications.sum().reset_index()
    hist_tot = hist_tot.assign(ti=hist_tot.term.map(term_index)).sort_values("ti").drop(columns="ti")
    return {"forecast": rec.round(1), "staffing": st, "backtest": bt, "history_total": hist_tot}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true"); ap.add_argument("--history"); ap.add_argument("--plan")
    ap.add_argument("--out", default="data/forecast/")
    a = ap.parse_args()
    if a.history:
        import validate
        try:
            hist = validate.demand_history(a.history)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        plan = pd.read_csv(a.plan) if a.plan else pd.DataFrame(columns=["term", "region", "partner_schools"])
        res, prefix = run(hist, plan, a.out), ""
    else:
        hist, plan = demo_history()
        res, prefix = run(hist, plan, a.out), "demo_"
    for k, v in res.items():
        v.to_csv(Path(a.out) / f"{prefix}{k}.csv", index=False)
    print(res["forecast"][res["forecast"].level.str.match("Total|Course")].to_string(index=False))
    print(res["staffing"][res["staffing"].case == "likely"].to_string(index=False))
    print(res["backtest"].to_string(index=False))


if __name__ == "__main__":
    main()
