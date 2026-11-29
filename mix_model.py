"""
Outreach mix model + regional experiments (Phase 4, step 2): what each channel really adds, and
where the next hour or dollar should go.

1. Marketing mix model (MMM). Weekly applications per region are modeled as
      applications = region size x (seasonal baseline + sum over channels of effect)
   where each channel's effect has carryover (an info session keeps paying off for weeks:
   geometric adstock) and saturation (the tenth post adds less than the first: Hill curve).
   Fit by penalized maximum likelihood (Poisson-style weights, Bayesian-style priors as penalties),
   with uncertainty from a bootstrap over regions.

2. Geo experiment. Turn one channel up in a random set of regions for a few weeks. The lift is
   measured with synthetic control: a weighted blend of untreated regions that tracked the treated
   ones before the test. A placebo test (pretend random control regions were treated) gives the
   p-value.

3. Calibration. Observational data can fool an MMM: if info sessions get scheduled when interest
   is already high, the model credits them for demand they didn't create. The experiment's
   measured lift is fed back as a constraint, so the model's estimate for that channel is
   anchored to cause and effect.

4. Planner. Response curves per channel and the budget split that maximizes predicted
   applications for a given total (unit costs are inputs CodePath sets).

--demo simulates 24 regions x 104 weeks with known channel effects, including that confounding,
and checks each step against the truth. Real input: templates/weekly_outreach_template.csv.

Usage
  python3 mix_model.py --demo --out data/phase4/
  python3 mix_model.py --weekly weekly_outreach.csv --experiment geo_test.csv --out data/phase4/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares, minimize

CHANNELS = ["info_sessions", "tech_fellow_hours", "social_spend", "creator_posts", "email_sends_k"]
LABELS = {"info_sessions": "Info sessions", "tech_fellow_hours": "Tech Fellow hours", "social_spend": "Paid social ($)",
          "creator_posts": "Creator posts", "email_sends_k": "Email (thousand sends)"}
UNIT_COST = {"info_sessions": 300.0, "tech_fellow_hours": 25.0, "social_spend": 1.0, "creator_posts": 250.0,
             "email_sends_k": 5.0}  # dollars or staff-time equivalent per unit; CodePath should set these
TRUE = {"alpha": [0.6, 0.5, 0.3, 0.4, 0.1], "k": [3.0, 15.0, 800.0, 1.0, 4.0], "beta": [0.35, 0.30, 0.18, 0.12, 0.20]}
NF = 3  # Fourier harmonics for the academic-year season


def adstock(x, alpha):
    out = np.zeros_like(x, float)
    acc = np.zeros(x.shape[1:]) if x.ndim > 1 else 0.0
    for t in range(len(x)):
        acc = x[t] + alpha * acc
        out[t] = acc
    return out


def hill(x, k, shape=1.0):
    return x ** shape / (x ** shape + k ** shape)


def fourier(weeks, nf=NF, period=52.0):
    t = np.asarray(weeks, float)
    cols = []
    for h in range(1, nf + 1):
        cols += [np.sin(2 * np.pi * h * t / period), np.cos(2 * np.pi * h * t / period)]
    return np.column_stack(cols)


# ---------------------------------------------------------------- demo data
def demo_panel(R=24, W=104, seed=0, confound=True):
    rng = np.random.default_rng(seed)
    size = rng.uniform(15, 70, R)
    wk = np.arange(W)
    F = fourier(wk)
    season = np.exp(F @ np.array([0.10, 0.35, -0.15, 0.10, 0.05, -0.05]))
    shock = np.zeros((W, R))                        # unobserved local interest (e.g. a viral post)
    for r in range(R):
        e = 0
        for t in range(W):
            e = 0.8 * e + rng.normal(0, 0.07); shock[t, r] = e
    X = np.zeros((len(CHANNELS), W, R))
    X[0] = rng.poisson(np.clip(1.2 * season[:, None] + (3.0 * shock if confound else 0), 0.05, None))
    X[1] = rng.gamma(4, 3.5, (W, R)) * season[:, None]
    X[2] = rng.gamma(2, 350, (W, R)) * (rng.random((W, R)) < 0.7)
    X[3] = rng.poisson(0.6, (W, R))
    X[4] = rng.gamma(3, 1.3, (W, R)) * (rng.random((W, R)) < 0.5)
    effect = sum(TRUE["beta"][c] * hill(adstock(X[c], TRUE["alpha"][c]), TRUE["k"][c]) for c in range(len(CHANNELS)))
    mu = size[None, :] * (season[:, None] * np.exp(shock) + effect)
    y = rng.poisson(mu)
    rows = []
    for r in range(R):
        for t in range(W):
            rows.append({"week": t, "region": f"R{r:02d}", "applications": int(y[t, r]),
                         **{c: float(X[i, t, r]) for i, c in enumerate(CHANNELS)}})
    df = pd.DataFrame(rows)
    contrib = {c: float((size[None, :] * TRUE["beta"][i] * hill(adstock(X[i], TRUE["alpha"][i]), TRUE["k"][i])).sum())
               for i, c in enumerate(CHANNELS)}
    truth = {"size": size, "contrib": contrib, "total": float(mu.sum()), "season": season}
    return df, truth


def add_geo_test(df, truth, regions=8, start=80, weeks=12, extra=3.0, seed=1):
    """Randomly pick regions, add `extra` info sessions a week, regenerate their applications with the true model."""
    rng = np.random.default_rng(seed)
    regs = sorted(df.region.unique())
    treated = list(rng.choice(regs, regions, replace=False))
    df = df.copy()
    lift = 0.0
    for r in treated:
        m = df.region == r
        g = df[m].sort_values("week")
        x0 = g.info_sessions.to_numpy()
        x1 = x0 + np.where(g.week.between(start, start + weeks - 1), extra, 0)
        s = truth["size"][regs.index(r)]
        a = TRUE["alpha"][0]; k = TRUE["k"][0]; b = TRUE["beta"][0]
        d = s * b * (hill(adstock(x1, a), k) - hill(adstock(x0, a), k))
        add = rng.poisson(np.clip(d, 0, None))
        df.loc[g.index, "applications"] = g.applications.to_numpy() + add
        df.loc[g.index, "info_sessions"] = x1
        lift += d[(g.week >= start).to_numpy()].sum()
    exp = {"channel": "info_sessions", "treated": treated, "start": start, "weeks": weeks, "extra_per_week": extra,
           "true_incremental": float(lift)}
    return df, exp


# ---------------------------------------------------------------- MMM
class MMM:
    def __init__(self, df, priors=None):
        self.regions = sorted(df.region.unique())
        self.weeks = np.sort(df.week.unique())
        piv = lambda c: df.pivot(index="week", columns="region", values=c).loc[self.weeks, self.regions].to_numpy(float)
        self.y = piv("applications")
        self.X = np.stack([piv(c) for c in CHANNELS])
        self.F = fourier(self.weeks)
        self.med = np.array([np.median(x[x > 0]) if (x > 0).any() else 1.0 for x in self.X])
        self.priors = priors or {}
        self.calib = []
        self.data_scale = 1.0   # >1 down-weights autocorrelated weekly data (effective sample size)

    # parameter vector: log size (R), fourier (2NF), per channel: logit alpha, log k, log beta
    def unpack(self, th):
        R, nf2, C = len(self.regions), 2 * NF, len(CHANNELS)
        ls, fo = th[:R], th[R:R + nf2]
        ch = th[R + nf2:].reshape(C, 3)
        return np.exp(ls), fo, 1 / (1 + np.exp(-ch[:, 0])), np.exp(ch[:, 1]) * self.med, np.exp(ch[:, 2])

    def channel_effects(self, th, X=None):
        X = self.X if X is None else X
        s, fo, a, k, b = self.unpack(th)
        return np.stack([b[c] * hill(adstock(X[c], a[c]), k[c]) for c in range(len(CHANNELS))])

    def mu(self, th, X=None):
        s, fo, a, k, b = self.unpack(th)
        return s[None, :] * (np.exp(self.F @ fo)[:, None] + self.channel_effects(th, X).sum(0))

    def resid(self, th):
        m = self.mu(th)
        r = ((self.y - m) / np.sqrt(np.maximum(m, 1.0))).ravel() / self.data_scale
        C = len(CHANNELS); ch = th[-3 * C:].reshape(C, 3)
        pri = np.r_[(ch[:, 0] - 0.0) / 1.5, (ch[:, 1] - 0.0) / 1.0, (ch[:, 2] - np.log(0.2)) / 1.5]
        cal = []
        for e in self.calib:
            # The experiment is randomized; the weekly data is not, and can be confidently wrong for a
            # confounded channel. So the experiment acts as a near-hard constraint (weight 10x its
            # standard error); its own uncertainty enters through the bootstrap instead.
            cal.append((self.incremental(th, e) - e["measured"]) / (0.1 * e["se"]))
        return np.r_[r, pri, cal]

    def incremental(self, th, e):
        """Model-implied extra applications from the experiment's change, in its treated regions."""
        c = CHANNELS.index(e["channel"])
        X1 = self.X.copy()
        X0 = self.X.copy()
        idx = [self.regions.index(r) for r in e["treated"]]
        wmask = (self.weeks >= e["start"]) & (self.weeks < e["start"] + e["weeks"])
        for i in idx:
            X0[c, wmask, i] = np.maximum(X0[c, wmask, i] - e["extra_per_week"], 0)
        s = self.unpack(th)[0]
        d = (self.channel_effects(th, X1)[c] - self.channel_effects(th, X0)[c]) * s[None, :]
        return float(d[self.weeks >= e["start"]][:, idx].sum())

    def autocorr_scale(self, th=None):
        """Weekly residuals are autocorrelated (local interest drifts), so 2,500 region-weeks carry far
        less information than 2,500 independent points. Variance inflation (1+rho)/(1-rho)."""
        th = self.th if th is None else th
        m = self.mu(th)
        e = (self.y - m) / np.sqrt(np.maximum(m, 1.0))
        rho = float(np.clip(np.mean([np.corrcoef(e[1:, r], e[:-1, r])[0, 1] for r in range(e.shape[1])]), 0, 0.95))
        return rho, float(np.sqrt((1 + rho) / (1 - rho)))

    def init(self):
        R = len(self.regions)
        return np.r_[np.log(self.y.mean(0) + 1), np.zeros(2 * NF), np.tile([0.0, 0.0, np.log(0.2)], len(CHANNELS))]

    def fit(self, th0=None):
        th0 = self.init() if th0 is None else th0
        r = least_squares(self.resid, th0, method="trf", max_nfev=400, x_scale="jac")
        self.th = r.x
        return self

    def contributions(self, th=None):
        th = self.th if th is None else th
        s = self.unpack(th)[0]
        eff = self.channel_effects(th) * s[None, None, :]
        tot = self.mu(th).sum()
        return {c: float(eff[i].sum()) for i, c in enumerate(CHANNELS)}, float(tot)

    def response(self, th=None, grid=40):
        """Steady-state weekly applications per average region vs weekly units of each channel."""
        th = self.th if th is None else th
        s, fo, a, k, b = self.unpack(th)
        rows = []
        for c, name in enumerate(CHANNELS):
            cur = self.X[c].mean()
            for x in np.linspace(0, 3 * max(cur, 1e-9), grid):
                rows.append({"channel": name, "units_per_week": x, "current_units": cur,
                             "apps_per_region_week": float(s.mean() * b[c] * hill(x / (1 - a[c]), k[c]))})
        return pd.DataFrame(rows)


def backtest(df, holdout_weeks=12):
    last = df.week.max()
    tr = df[df.week <= last - holdout_weeks]
    m = MMM(tr).fit()
    full = MMM(df)
    th = m.th
    mu = full.mu(th)
    test = full.weeks > last - holdout_weeks
    y = full.y[test].sum(axis=1); p = mu[test].sum(axis=1)
    naive = full.y[(full.weeks > last - 2 * holdout_weeks) & ~test].sum(axis=1).mean()
    return {"mape_model": float(np.mean(np.abs(p - y) / y)), "mape_naive_last_weeks": float(np.mean(np.abs(naive - y) / y))}


def bootstrap(df, reps=20, seed=0, calib=None, scale=1.0):
    rng = np.random.default_rng(seed)
    regs = sorted(df.region.unique())
    out = []
    for b in range(reps):
        pick = rng.choice(regs, len(regs), replace=True)
        parts = [df[df.region == r].assign(region=f"{r}_{i}") for i, r in enumerate(pick)]
        d = pd.concat(parts)
        m = MMM(d); m.data_scale = scale
        if calib:
            for e in calib:
                tr = [f"{r}_{i}" for i, r in enumerate(pick) if r in e["treated"]]
                if tr:
                    m.calib.append({**e, "treated": tr, "measured": e["measured"] * len(tr) / len(e["treated"]),
                                    "se": e["se"] * np.sqrt(len(tr) / len(e["treated"]))})
        m.fit()
        c, tot = m.contributions()
        out.append({k: v / tot for k, v in c.items()} | {"_th": m.th[-3 * len(CHANNELS):]})
    return out


# ---------------------------------------------------------------- geo experiment (synthetic control)
def synthetic_control(df, treated, start, pre_weeks=40, weeks=12):
    piv = df.pivot(index="week", columns="region", values="applications")
    tr = piv[treated].sum(axis=1)
    ctrl = piv.drop(columns=treated)
    pre = (piv.index >= start - pre_weeks) & (piv.index < start)
    post = (piv.index >= start) & (piv.index < start + weeks)
    A, b = ctrl[pre].to_numpy(float), tr[pre].to_numpy(float)
    n = A.shape[1]
    # weights >= 0 and a free scale (treated group is bigger than any one region)
    f = lambda w: ((A @ w - b) ** 2).sum()
    w0 = np.full(n, b.mean() / A.mean(1).mean() / n)
    w = minimize(f, w0, bounds=[(0, None)] * n, method="L-BFGS-B").x
    synth = ctrl.to_numpy(float) @ w
    gap = tr.to_numpy(float) - synth
    return {"weights": pd.Series(w, index=ctrl.columns), "gap": pd.Series(gap, index=piv.index),
            "lift": float(gap[post].sum()), "pre_rmse": float(np.sqrt(np.mean(gap[pre] ** 2))),
            "pre_mean": float(b.mean())}


def geo_readout(df, exp, placebos=200, seed=0):
    sc = synthetic_control(df, exp["treated"], exp["start"], weeks=exp["weeks"])
    rng = np.random.default_rng(seed)
    ctrl = [r for r in df.region.unique() if r not in exp["treated"]]
    base = df[~df.region.isin(exp["treated"])]
    pl = []
    if len(ctrl) < len(exp["treated"]) + 2:          # too few untreated regions for a placebo test
        se = sc["pre_rmse"] * np.sqrt(exp["weeks"])
        return {"lift": sc["lift"], "se": se, "ci90_low": sc["lift"] - 1.645 * se, "ci90_high": sc["lift"] + 1.645 * se,
                "p_value": float("nan"), "pre_fit_rmse": sc["pre_rmse"], "gap": sc["gap"], "weights": sc["weights"]}
    for _ in range(placebos):
        fake = list(rng.choice(ctrl, len(exp["treated"]), replace=False))
        s = synthetic_control(base, fake, exp["start"], weeks=exp["weeks"])
        pl.append(s["lift"] / max(s["pre_rmse"], 1e-9))
    stat = sc["lift"] / max(sc["pre_rmse"], 1e-9)
    p = (1 + np.sum(np.abs(pl) >= abs(stat))) / (placebos + 1)
    pl_lifts = np.array(pl) * sc["pre_rmse"]
    se = float(np.std(pl_lifts, ddof=1))
    return {"lift": sc["lift"], "se": se, "ci90_low": sc["lift"] - 1.645 * se, "ci90_high": sc["lift"] + 1.645 * se,
            "p_value": float(p), "pre_fit_rmse": sc["pre_rmse"], "gap": sc["gap"], "weights": sc["weights"]}


# ---------------------------------------------------------------- planner
def plan_budget(m, total=None, cost=UNIT_COST, th=None):
    th = m.th if th is None else th
    s, fo, a, k, b = m.unpack(th)
    cvec = np.array([cost[c] for c in CHANNELS])
    cur = m.X.mean(axis=(1, 2))
    total = float(cur @ cvec) if total is None else total

    def apps(units):
        return float(s.mean() * sum(b[c] * hill(units[c] / (1 - a[c]), k[c]) for c in range(len(CHANNELS))))

    cons = [{"type": "eq", "fun": lambda u: u @ cvec - total}]
    best = None
    for start in [cur * total / max(cur @ cvec, 1e-9), np.full(len(CHANNELS), total / cvec.sum())]:
        # stay within 3x of what has been observed: the curves are not known far outside the data
        bnds = [(0, 3 * max(cur[i], 1e-6)) for i in range(len(CHANNELS))]
        r = minimize(lambda u: -apps(u), np.minimum(start, [b[1] for b in bnds]), bounds=bnds, constraints=cons, method="SLSQP")
        if best is None or r.fun < best.fun:
            best = r
    rec = best.x
    rows = [{"channel": c, "label": LABELS[c], "unit_cost": cvec[i], "current_units_per_week": cur[i],
             "recommended_units_per_week": rec[i], "current_spend": cur[i] * cvec[i], "recommended_spend": rec[i] * cvec[i],
             "marginal_apps_per_100_dollars": float(100 * s.mean() * b[i] * k[i] / (1 - a[i]) /
                                                    ((cur[i] / (1 - a[i]) + k[i]) ** 2) / cvec[i])}
            for i, c in enumerate(CHANNELS)]
    return pd.DataFrame(rows), apps(cur), apps(rec)


# ---------------------------------------------------------------- run
def run(df, exp=None, truth=None, reps=20, out=None):
    out = Path(out) if out else None
    res = {}
    m0 = MMM(df).fit()
    c0, tot0 = m0.contributions()
    rho, scale = m0.autocorr_scale()
    calib = None
    if exp is not None:
        g = geo_readout(df, exp)
        res["geo"] = pd.DataFrame([{"channel": exp["channel"], "regions_treated": len(exp["treated"]),
                                    "weeks": exp["weeks"], "extra_per_week": exp["extra_per_week"],
                                    "measured_lift": g["lift"], "ci90_low": g["ci90_low"], "ci90_high": g["ci90_high"],
                                    "p_value": g["p_value"], "pre_fit_rmse": g["pre_fit_rmse"],
                                    "uncalibrated_model_lift": m0.incremental(m0.th, exp),
                                    "residual_autocorrelation": rho,
                                    **({"true_lift": exp["true_incremental"]} if "true_incremental" in exp else {})}])
        piv = df.pivot(index="week", columns="region", values="applications")
        res["geo_gap"] = pd.DataFrame({"week": g["gap"].index, "treated": piv[exp["treated"]].sum(axis=1).values,
                                       "synthetic": piv[exp["treated"]].sum(axis=1).values - g["gap"].values})
        calib = [{**exp, "measured": g["lift"], "se": max(g["se"], 1.0)}]
    m1 = MMM(df); m1.data_scale = scale
    if calib:
        m1.calib = calib
    m1.fit(m0.th)
    c1, tot1 = m1.contributions()
    boots = bootstrap(df, reps=reps, calib=calib, scale=scale)
    rows = []
    for c in CHANNELS:
        bs = np.array([b[c] for b in boots])
        r = {"channel": c, "label": LABELS[c], "share_uncalibrated": c0[c] / tot0, "share": c1[c] / tot1,
             "low90": float(np.quantile(bs, .05)), "high90": float(np.quantile(bs, .95))}
        if truth is not None:
            r["share_true"] = truth["contrib"][c] / truth["total"]
        rows.append(r)
    res["contributions"] = pd.DataFrame(rows)
    if "geo" in res:
        res["geo"]["calibrated_model_lift"] = m1.incremental(m1.th, exp)
    plan, now, best = plan_budget(m1)
    boot_gain = []
    for b in boots:
        th = m1.th.copy(); th[-3 * len(CHANNELS):] = b["_th"]
        _, n_, _ = plan_budget(m1, th=th)
        s, fo, a, k, bb = m1.unpack(th)
        rec = plan.recommended_units_per_week.to_numpy()
        boot_gain.append(float(s.mean() * sum(bb[c] * hill(rec[c] / (1 - a[c]), k[c]) for c in range(len(CHANNELS)))) / n_ - 1)
    res["plan"] = plan
    res["plan_summary"] = pd.DataFrame([{"weekly_budget": float(plan.current_spend.sum()),
                                         "apps_per_region_week_now": now, "apps_per_region_week_recommended": best,
                                         "gain_pct": 100 * (best / now - 1),
                                         "gain_pct_low90": 100 * np.quantile(boot_gain, .05),
                                         "gain_pct_high90": 100 * np.quantile(boot_gain, .95)}])
    res["response_curves"] = m1.response()
    bt = backtest(df)
    res["backtest"] = pd.DataFrame([bt])
    if truth is not None:
        tr = np.array([truth["contrib"][c] / truth["total"] for c in CHANNELS])
        e0 = np.abs(res["contributions"].share_uncalibrated - tr).mean() * 100
        e1 = np.abs(res["contributions"].share - tr).mean() * 100
        cover = ((res["contributions"].low90 <= tr) & (tr <= res["contributions"].high90)).mean()
        res["check"] = pd.DataFrame([{"mean_abs_error_pts_uncalibrated": e0, "mean_abs_error_pts_calibrated": e1,
                                      "info_sessions_error_pts_uncalibrated": abs(res["contributions"].share_uncalibrated[0] - tr[0]) * 100,
                                      "info_sessions_error_pts_calibrated": abs(res["contributions"].share[0] - tr[0]) * 100,
                                      "ci90_covers_truth_share": cover, **bt}])
    if out:
        out.mkdir(parents=True, exist_ok=True)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--weekly"); ap.add_argument("--experiment", help="geo test: channel,treated (|-separated),start,weeks,extra_per_week")
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--out", default="data/phase4/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.weekly:
        import validate
        try:
            df = validate.weekly_outreach(a.weekly, CHANNELS)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        exp = None
        if a.experiment:
            e = pd.read_csv(a.experiment).iloc[0]
            exp = {"channel": e.channel, "treated": str(e.treated).split("|"), "start": int(e.start),
                   "weeks": int(e.weeks), "extra_per_week": float(e.extra_per_week)}
        res, prefix = run(df, exp, None, a.reps), "mmm_"
    else:
        df, truth = demo_panel()
        df, exp = add_geo_test(df, truth)
        truth["contrib"]["info_sessions"] += exp["true_incremental"]; truth["total"] += exp["true_incremental"]
        res, prefix = run(df, exp, truth, a.reps), "demo_mmm_"
    for k, v in res.items():
        v.to_csv(out / f"{prefix}{k}.csv", index=False)
    for k in ("contributions", "geo", "plan", "plan_summary", "check"):
        if k in res:
            print(res[k].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
