"""
Student Choice Simulator: how much each course feature changes a student's choice to apply.

A choice-based conjoint study. Students see pairs of made-up CodePath course versions (weekly
hours, college credit, certificate, format, start term, interview prep, employer access) plus
"I wouldn't apply to either", and pick one. From those choices a hierarchical Bayesian
multinomial logit (HB-MNL) estimates what every feature is worth to every student, with
uncertainty. The simulator then predicts the share of students who would apply to any course
design, overall and by group (community college vs four-year, first-generation vs not).

Steps
  1. design()     builds an efficient questionnaire (D-efficient swap search, several versions)
  2. survey_md()  writes it as a questionnaire anyone can paste into Google Forms or Qualtrics
  3. fit_hb()     HB-MNL by Gibbs sampling with a Metropolis step per respondent
  4. simulate()   share of students who would apply, by group, for any set of course designs

Without real responses, --demo simulates 400 students whose true preferences are known
(anchored to our Fall 2026 survey: time is the top barrier), fits the model, and checks it
recovers them.

Usage
  python3 choice_study.py --demo --out data/choice/
  python3 choice_study.py --design-only --versions 4 --tasks 12 --out data/choice/
  python3 choice_study.py --responses responses.csv --design data/choice/design.csv --out data/choice/
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import invwishart

# ---------------------------------------------------------------- attributes and coding
ATTRS = {
    "hours": [3, 5, 8, 10],                                   # weekly hours, coded linear
    "credit": ["No college credit", "College credit"],
    "certificate": ["No certificate", "Certificate"],
    "format": ["Live online", "Self-paced", "Hybrid (some in person)"],
    "start": ["Fall start", "Spring start", "Summer start"],
    "interview_prep": ["No interview prep", "Interview prep included"],
    "employer": ["No employer access", "Employer showcase", "Guaranteed first-round interview"],
}
PARAMS = ["hours (per hour)", "College credit", "Certificate", "Self-paced", "Hybrid (some in person)",
          "Spring start", "Summer start", "Interview prep included", "Employer showcase",
          "Guaranteed first-round interview", "None (wouldn't apply)"]
K = len(PARAMS)
J = 3  # two courses + "neither"


def code_profile(p: dict) -> np.ndarray:
    """One course profile -> parameter row (the 'neither' option is coded separately)."""
    x = np.zeros(K)
    x[0] = p["hours"]
    x[1] = p["credit"] == ATTRS["credit"][1]
    x[2] = p["certificate"] == ATTRS["certificate"][1]
    x[3] = p["format"] == "Self-paced"
    x[4] = p["format"] == "Hybrid (some in person)"
    x[5] = p["start"] == "Spring start"
    x[6] = p["start"] == "Summer start"
    x[7] = p["interview_prep"] == ATTRS["interview_prep"][1]
    x[8] = p["employer"] == "Employer showcase"
    x[9] = p["employer"] == "Guaranteed first-round interview"
    return x


NONE_ROW = np.eye(K)[K - 1]


def design_matrix(design: pd.DataFrame) -> dict:
    """design rows (version, task, alt=1/2, attrs) -> {(version, task): X (J x K)}."""
    out = {}
    for (v, t), g in design.groupby(["version", "task"]):
        g = g.sort_values("alt")
        rows = [code_profile(r) for r in g[list(ATTRS)].to_dict("records")]
        out[(v, t)] = np.vstack(rows + [NONE_ROW])
    return out


# ---------------------------------------------------------------- design
def _d_error(Xs):
    info = np.zeros((K, K))
    for X in Xs:
        Xc = X - X.mean(0)              # utility-neutral (beta = 0) MNL information
        info += Xc.T @ Xc / J
    sign, logdet = np.linalg.slogdet(info)
    return np.inf if sign <= 0 else np.exp(-logdet / K)


def design(versions=4, tasks=12, seed=7, sweeps=6):
    """Level-balanced random start, then level-preserving swap search to lower D-error. No identical pairs."""
    rng = np.random.default_rng(seed)
    names = list(ATTRS)
    rows = []
    for v in range(1, versions + 1):
        prof = {a: [] for a in names}
        n = tasks * 2
        for a, levels in ATTRS.items():
            col = np.resize(np.arange(len(levels)), n)
            rng.shuffle(col)
            prof[a] = col
        L = np.array([prof[a] for a in names]).T  # (n, attrs) level indices

        def mats(L):
            out = []
            for t in range(tasks):
                rs = [code_profile({a: ATTRS[a][L[2 * t + k, i]] for i, a in enumerate(names)}) for k in (0, 1)]
                out.append(np.vstack(rs + [NONE_ROW]))
            return out

        def ok(L):
            return all((L[2 * t] != L[2 * t + 1]).sum() >= 2 for t in range(tasks))

        while not ok(L):                     # reshuffle until no pair is (nearly) identical
            for i in range(L.shape[1]):
                rng.shuffle(L[:, i])
        best = _d_error(mats(L))
        # Swap search: exchange one attribute's levels between two profiles. Swaps keep every level
        # shown equally often (level balance), so no level drops out of the design (a pure D-error
        # search would show only 3 and 10 hours, since extremes are most informative for a slope).
        for _ in range(sweeps):
            for r1 in rng.permutation(n):
                for i in range(len(names)):
                    r2 = int(rng.integers(n))
                    if L[r1, i] == L[r2, i]:
                        continue
                    L2 = L.copy(); L2[r1, i], L2[r2, i] = L[r2, i], L[r1, i]
                    if not ok(L2):
                        continue
                    dd = _d_error(mats(L2))
                    if dd < best:
                        best, L = dd, L2
        if not ok(L):
            raise RuntimeError("design has identical pairs; try another seed")
        for t in range(tasks):
            for k in (0, 1):
                rows.append({"version": v, "task": t + 1, "alt": k + 1,
                             **{a: ATTRS[a][L[2 * t + k, i]] for i, a in enumerate(names)}})
    d = pd.DataFrame(rows)
    d.attrs["d_error"] = float(np.mean([_d_error([m for m in design_matrix(d[d.version == v]).values()])
                                        for v in d.version.unique()]))
    return d


def survey_md(d: pd.DataFrame) -> str:
    lines = ["# CodePath course choice survey", "",
             "Intro to show respondents: *CodePath offers free tech courses for college students. "
             "Below are pairs of possible courses. For each pair, pick the one you would apply to, "
             "or pick \"I wouldn't apply to either\". There are no right answers.*", "",
             "Assign each respondent one version at random (record it). Ask at the end: "
             "community college or four-year? First in your family to attend college? (yes/no)", ""]
    labels = {"hours": lambda x: f"{x} hours a week"}
    for v, gv in d.groupby("version"):
        lines += [f"## Version {v}", ""]
        for t, g in gv.groupby("task"):
            a, b = [r for _, r in g.sort_values("alt").iterrows()]
            lines += [f"**Question {t}.** Which course would you apply to?", "",
                      "| | Course A | Course B |", "|---|---|---|"]
            for att in ATTRS:
                f = labels.get(att, lambda x: x)
                lines.append(f"| {att.replace('_', ' ').capitalize()} | {f(a[att])} | {f(b[att])} |")
            lines += ["", "- Course A", "- Course B", "- I wouldn't apply to either", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- simulation (demo)
TRUE_MU = np.array([-0.32, 0.55, 0.35, 0.15, -0.30, 0.0, -0.25, 0.65, 0.45, 1.05, -0.9])
SEG_SHIFT = {"cc": np.array([-0.15, 0.45, 0.0, 0.10, -0.10, 0, 0, 0, 0, 0, 0]),
             "first_gen": np.array([-0.05, 0.0, 0.20, 0, 0, 0, 0, 0.15, 0, 0.30, 0])}
TRUE_SD = np.array([0.10, 0.35, 0.30, 0.35, 0.35, 0.20, 0.25, 0.35, 0.30, 0.40, 0.8])


def simulate_respondents(d, n=400, seed=11, holdout_tasks=2):
    rng = np.random.default_rng(seed)
    versions = sorted(d.version.unique())
    Xd = design_matrix(d)
    seg = pd.DataFrame({"respondent_id": [f"r{i:04d}" for i in range(n)],
                        "version": rng.choice(versions, n),
                        "cc": rng.random(n) < 0.40, "first_gen": rng.random(n) < 0.45})
    B = TRUE_MU + rng.normal(size=(n, K)) * TRUE_SD
    B += np.outer(seg.cc, SEG_SHIFT["cc"]) + np.outer(seg.first_gen, SEG_SHIFT["first_gen"])
    rows = []
    for i, r in seg.iterrows():
        for (v, t), X in Xd.items():
            if v != r.version:
                continue
            u = X @ B[i] + rng.gumbel(size=J)
            rows.append({"respondent_id": r.respondent_id, "version": v, "task": t,
                         "choice": int(np.argmax(u) + 1) % J})   # 1, 2, or 0 = neither
    # holdout tasks: random pairs not in the design, for checking predictions
    hold = []
    names = list(ATTRS)
    for i in range(n):
        for h in range(holdout_tasks):
            ps = [{a: ATTRS[a][rng.integers(len(ATTRS[a]))] for a in names} for _ in (0, 1)]
            X = np.vstack([code_profile(p) for p in ps] + [NONE_ROW])
            u = X @ B[i] + rng.gumbel(size=J)
            hold.append((i, X, int(np.argmax(u))))
    return pd.DataFrame(rows), seg, B, hold


# ---------------------------------------------------------------- HB-MNL
def _arrays(resp, d):
    Xd = design_matrix(d)
    ids = sorted(resp.respondent_id.unique())
    T = resp.groupby("respondent_id").size().max()
    X = np.zeros((len(ids), T, J, K)); Y = np.zeros((len(ids), T), int); M = np.zeros((len(ids), T), bool)
    pos = {r: i for i, r in enumerate(ids)}
    for r, g in resp.groupby("respondent_id"):
        i = pos[r]
        for k, row in enumerate(g.sort_values("task").itertuples()):
            X[i, k] = Xd[(row.version, row.task)]
            Y[i, k] = (row.choice - 1) % J            # choice 1 -> 0, 2 -> 1, 0 -> 2 (neither)
            M[i, k] = True
    return ids, X, Y, M


def _ll(B, X, Y, M):
    U = np.einsum("ntjk,nk->ntj", X, B)
    U -= U.max(-1, keepdims=True)
    lp = U - np.log(np.exp(U).sum(-1, keepdims=True))
    ch = np.take_along_axis(lp, Y[..., None], -1)[..., 0]
    return (ch * M).sum(1)


def fit_hb(resp, d, iters=4000, burn=2000, thin=5, seed=3):
    rng = np.random.default_rng(seed)
    ids, X, Y, M = _arrays(resp, d)
    n = len(ids)
    nu = K + 3
    S0 = nu * np.eye(K) * 0.5
    B = np.zeros((n, K)); mu = np.zeros(K); Sig = np.eye(K)
    rho, acc_hist = 0.3, []
    ll = _ll(B, X, Y, M)
    draws_B, draws_mu, draws_S = [], [], []
    for it in range(iters):
        L = np.linalg.cholesky(Sig)
        Sinv = np.linalg.inv(Sig)
        prop = B + rho * rng.normal(size=(n, K)) @ L.T
        llp = _ll(prop, X, Y, M)
        dB, dP = B - mu, prop - mu
        lpr = -0.5 * np.einsum("nk,kl,nl->n", dP, Sinv, dP) + 0.5 * np.einsum("nk,kl,nl->n", dB, Sinv, dB)
        acc = np.log(rng.random(n)) < (llp - ll + lpr)
        B[acc], ll[acc] = prop[acc], llp[acc]
        a = acc.mean(); acc_hist.append(a)
        if it < burn and it % 50 == 49:
            rho *= np.exp(np.mean(acc_hist[-50:]) - 0.3)
        mu = rng.multivariate_normal(B.mean(0), Sig / n)
        dev = B - mu
        Sig = invwishart.rvs(df=nu + n, scale=S0 + dev.T @ dev, random_state=rng)
        if it >= burn and (it - burn) % thin == 0:
            draws_B.append(B.copy()); draws_mu.append(mu.copy()); draws_S.append(Sig.copy())
    out = {"ids": ids, "B": np.array(draws_B), "mu": np.array(draws_mu), "Sigma": np.array(draws_S),
           "accept": float(np.mean(acc_hist[burn:]))}
    return out


def fit_aggregate_mnl(resp, d):
    """Plain (everyone-the-same) logit, as a baseline. Newton-Raphson."""
    _, X, Y, M = _arrays(resp, d)
    Xf, Yf = X[M], Y[M]
    b = np.zeros(K)
    for _ in range(50):
        U = Xf @ b; U -= U.max(1, keepdims=True); P = np.exp(U); P /= P.sum(1, keepdims=True)
        g = (Xf[np.arange(len(Yf)), Yf] - np.einsum("tj,tjk->tk", P, Xf)).sum(0)
        Xm = np.einsum("tj,tjk->tk", P, Xf)
        H = -np.einsum("tj,tjk,tjl->kl", P, Xf, Xf) + Xm.T @ Xm
        step = np.linalg.solve(H - 1e-6 * np.eye(K), g)
        b -= step
        if np.abs(step).max() < 1e-8:
            break
    return b


# ---------------------------------------------------------------- results
def part_worths(fit, seg=None):
    """Posterior mean and 90% interval of the population mean, plus by group if seg given."""
    rows = []
    mu = fit["mu"]
    for k, p in enumerate(PARAMS):
        rows.append({"group": "All students", "parameter": p, "mean": mu[:, k].mean(),
                     "low90": np.quantile(mu[:, k], .05), "high90": np.quantile(mu[:, k], .95)})
    if seg is not None:
        segi = seg.set_index("respondent_id").loc[fit["ids"]]
        for name, mask in [("Community college", segi.cc.values), ("Four-year", ~segi.cc.values),
                           ("First-generation", segi.first_gen.values), ("Not first-generation", ~segi.first_gen.values)]:
            m = fit["B"][:, mask, :].mean(1)  # draws x K
            for k, p in enumerate(PARAMS):
                rows.append({"group": name, "parameter": p, "mean": m[:, k].mean(),
                             "low90": np.quantile(m[:, k], .05), "high90": np.quantile(m[:, k], .95)})
    return pd.DataFrame(rows).round(3)


def trade_offs(fit):
    """Each feature's worth in weekly hours: how many extra hours a week students would accept for it."""
    mu = fit["mu"]
    h = -mu[:, 0]
    rows = []
    for k in range(1, K - 1):
        w = mu[:, k] / h
        rows.append({"feature": PARAMS[k], "worth_hours_per_week": w.mean(),
                     "low90": np.quantile(w, .05), "high90": np.quantile(w, .95)})
    return pd.DataFrame(rows).sort_values("worth_hours_per_week", ascending=False).round(2)


def importance(fit):
    """Share of the total utility range each attribute accounts for, averaged over students."""
    B = fit["B"].mean(0)
    rng_ = {"Weekly hours": np.abs(B[:, 0]) * 7,
            "College credit": np.abs(B[:, 1]), "Certificate": np.abs(B[:, 2]),
            "Format": np.ptp(np.c_[np.zeros(len(B)), B[:, 3], B[:, 4]], 1),
            "Start term": np.ptp(np.c_[np.zeros(len(B)), B[:, 5], B[:, 6]], 1),
            "Interview prep": np.abs(B[:, 7]),
            "Employer access": np.ptp(np.c_[np.zeros(len(B)), B[:, 8], B[:, 9]], 1)}
    tot = sum(rng_.values())
    return (pd.DataFrame({"attribute": list(rng_), "importance": [float((v / tot).mean()) for v in rng_.values()]})
            .sort_values("importance", ascending=False).round(3))


BASELINE = {"hours": 8, "credit": "No college credit", "certificate": "Certificate", "format": "Live online",
            "start": "Fall start", "interview_prep": "No interview prep", "employer": "Employer showcase"}
SCENARIOS = {
    "Today's course (assumed)": {},
    "Cut to 5 hours a week": {"hours": 5},
    "Add college credit": {"credit": "College credit"},
    "Add interview prep": {"interview_prep": "Interview prep included"},
    "Guaranteed first-round interview": {"employer": "Guaranteed first-round interview"},
    "Self-paced option": {"format": "Self-paced"},
    "5 hours + credit + interview prep": {"hours": 5, "credit": "College credit", "interview_prep": "Interview prep included"},
}


def simulate(fit, profiles, seg=None):
    """Share of students who would apply to each profile when it is offered alone against 'not applying'.
    Uses every posterior draw of every student, so intervals reflect uncertainty."""
    B = fit["B"]  # draws x n x K
    out = []
    groups = {"All students": np.ones(B.shape[1], bool)}
    if seg is not None:
        s = seg.set_index("respondent_id").loc[fit["ids"]]
        groups.update({"Community college": s.cc.values, "Four-year": ~s.cc.values,
                       "First-generation": s.first_gen.values})
    for name, prof in profiles.items():
        x = code_profile(prof)
        u = B @ x - B[..., K - 1]                    # course vs neither
        p = 1 / (1 + np.exp(-u))                     # draws x n
        for gname, m in groups.items():
            share = p[:, m].mean(1)
            out.append({"scenario": name, "group": gname, "apply_share": share.mean(),
                        "low90": np.quantile(share, .05), "high90": np.quantile(share, .95)})
    df = pd.DataFrame(out)
    base = df[df.scenario == list(profiles)[0]].set_index("group").apply_share
    df["change_pts"] = (df.apply_share - df.group.map(base)) * 100
    return df.round(4)


def recovery_check(fit, B_true, hold, agg_beta):
    Bm = fit["B"].mean(0)
    mu = fit["mu"].mean(0)
    hit_hb = np.mean([np.argmax(X @ Bm[i]) == y for i, X, y in hold])
    hit_agg = np.mean([np.argmax(X @ agg_beta) == y for i, X, y in hold])
    return pd.DataFrame([
        {"check": "corr(estimated, true) population means", "value": float(np.corrcoef(mu, B_true.mean(0))[0, 1])},
        {"check": "mean abs error, population means", "value": float(np.abs(mu - B_true.mean(0)).mean())},
        {"check": "corr(estimated, true) individual part-worths", "value": float(np.corrcoef(Bm.ravel(), B_true.ravel())[0, 1])},
        {"check": "holdout hit rate, HB (per-student)", "value": float(hit_hb)},
        {"check": "holdout hit rate, plain logit (everyone the same)", "value": float(hit_agg)},
        {"check": "holdout hit rate, random guess", "value": 1 / J},
        {"check": "Metropolis acceptance rate", "value": fit["accept"]},
    ]).round(3)


def export_simulator(fit, seg, path, max_resp=400):
    """Compact posterior-mean part-worths per student, for the interactive simulator in the dashboard."""
    Bm = fit["B"].mean(0)[:max_resp]
    s = seg.set_index("respondent_id").loc[fit["ids"]].iloc[:max_resp] if seg is not None else None
    data = {"params": PARAMS, "attrs": ATTRS, "baseline": BASELINE,
            "students": [{"b": [round(float(v), 3) for v in Bm[i]],
                          "cc": bool(s.cc.iloc[i]) if s is not None else None,
                          "fg": bool(s.first_gen.iloc[i]) if s is not None else None} for i in range(len(Bm))]}
    Path(path).write_text(json.dumps(data))


def run(resp, d, seg, out, B_true=None, hold=None, iters=4000):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fit = fit_hb(resp, d, iters=iters, burn=iters // 2)
    pw = part_worths(fit, seg); pw.to_csv(out / "part_worths.csv", index=False)
    to = trade_offs(fit); to.to_csv(out / "trade_offs.csv", index=False)
    im = importance(fit); im.to_csv(out / "importance.csv", index=False)
    profiles = {k: {**BASELINE, **v} for k, v in SCENARIOS.items()}
    sim = simulate(fit, profiles, seg); sim.to_csv(out / "scenarios.csv", index=False)
    export_simulator(fit, seg, out / "simulator_students.json")
    res = {"fit": fit, "part_worths": pw, "trade_offs": to, "importance": im, "scenarios": sim}
    if B_true is not None:
        rc = recovery_check(fit, B_true, hold, fit_aggregate_mnl(resp, d))
        rc.to_csv(out / "recovery_check.csv", index=False)
        res["recovery"] = rc
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--design-only", action="store_true")
    ap.add_argument("--responses"); ap.add_argument("--design")
    ap.add_argument("--versions", type=int, default=4); ap.add_argument("--tasks", type=int, default=12)
    ap.add_argument("--iters", type=int, default=4000)
    ap.add_argument("--out", default="data/choice/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.responses:
        import validate
        try:
            d = pd.read_csv(a.design) if a.design else design(a.versions, a.tasks)
            resp, seg = validate.choice_responses(a.responses, d)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        res = run(resp, d, seg, out, iters=a.iters)
    else:
        d = design(a.versions, a.tasks)
        d.to_csv(out / "design.csv", index=False)
        (out / "survey.md").write_text(survey_md(d))
        print(f"design: {a.versions} versions x {a.tasks} questions, mean D-error {d.attrs['d_error']:.3f}")
        if a.design_only:
            return
        resp, seg, B, hold = simulate_respondents(d)
        res = run(resp, d, seg, out, B_true=B, hold=hold, iters=a.iters)
        print(res["recovery"].to_string(index=False))
    print(res["trade_offs"].to_string(index=False))
    print(res["scenarios"][res["scenarios"].group == "All students"].to_string(index=False))


if __name__ == "__main__":
    main()
