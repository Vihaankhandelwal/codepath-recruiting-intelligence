"""
Adaptive Website Engine: learns which headline + next step to show each kind of visitor.

Every visitor sees the same course page today, but they arrive with different doubts: a community
college student from TikTok, a senior at a partner school searching "free interview prep", someone
landing after applications close. A/B tests pick one winner for everyone and take months at
CodePath's traffic. A contextual bandit learns per context and keeps exploring.

  Context (privacy-safe only, no personal data): traffic source, device, application-cycle phase.
  Arms: message variants written with marketing (MESSAGES below, each answers one known doubt).
  Model: Bayesian logistic regression per arm (one-hot context + intercept), refit nightly on all
         logged data; Thompson sampling picks the variant (sample a model, show its best variant).
  Guardrails: a permanent 10% uniform-random holdout for measurement, a safe default if anything
         fails, and logged propensities so any policy can be evaluated offline (inverse propensity).

--demo simulates 45 days x 1,500 visitors a day with known click-to-apply rates and compares:
static page (one message for all), a classic A/B test (equal split for 3 weeks, then the winner),
and the bandit. bandit_server.py serves the live model; website_snippet.js calls it.

Usage
  python3 website_bandit.py --demo --out data/website/
  python3 website_bandit.py --refit logs.csv --model data/website/model.json     # nightly refit
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

MESSAGES = {
    "free_5hrs": "Free. About 5 hours a week. Built for busy students.",
    "internship": "Get ready for your first tech internship.",
    "no_cs_major": "No CS major needed. Start from zero.",
    "is_legit": "Free and nonprofit. See exactly how it works and who it's for.",
    "interview_prep": "Free technical interview prep for college students.",
    "waitlist": "Applications open soon. Join the list and get a reminder.",
}
ARMS = list(MESSAGES)
SOURCES = ["search", "instagram", "tiktok", "creator", "partner_school", "direct"]
DEVICES = ["mobile", "desktop"]
PHASES = ["open", "closing_soon", "closed"]
DEFAULT_ARM = "free_5hrs"


def features(source, device, phase):
    x = [1.0]
    x += [float(source == s) for s in SOURCES[1:]]
    x += [float(device == "desktop")]
    x += [float(phase == p) for p in PHASES[1:]]
    return np.array(x)


D = len(features("search", "mobile", "open"))


# ---------------------------------------------------------------- the model
class BayesLogit:
    """Per-arm Bayesian logistic regression, Laplace approximation, Gaussian prior N(m0, s0^2)."""

    def __init__(self, prior_mean=-3.0, prior_sd=1.5):
        self.m = {a: np.r_[prior_mean, np.zeros(D - 1)] for a in ARMS}
        self.P = {a: np.diag(np.r_[1 / prior_sd ** 2, np.full(D - 1, 1 / 1.0 ** 2)]) for a in ARMS}
        self.m0 = {a: v.copy() for a, v in self.m.items()}
        self.P0 = {a: v.copy() for a, v in self.P.items()}

    def refit(self, X, arm, y):
        for a in ARMS:
            k = arm == a
            Xa, ya = X[k], y[k]
            w = self.m0[a].copy()
            for _ in range(25):
                p = 1 / (1 + np.exp(-Xa @ w))
                g = Xa.T @ (ya - p) - self.P0[a] @ (w - self.m0[a])
                H = (Xa * (p * (1 - p))[:, None]).T @ Xa + self.P0[a]
                step = np.linalg.solve(H, g)
                w += step
                if np.abs(step).max() < 1e-7:
                    break
            self.m[a], self.P[a] = w, H if len(Xa) else self.P0[a]
        return self

    def sample_scores(self, x, rng):
        return {a: float(x @ rng.multivariate_normal(self.m[a], np.linalg.inv(self.P[a]))) for a in ARMS}

    def mean_scores(self, x):
        return {a: float(x @ self.m[a]) for a in ARMS}

    def action_probs(self, x, rng, explore=0.10, n=2000):
        """P(show each arm | context) under explore + Thompson sampling. Thompson sampling's choice
        distribution is exactly the probability each arm is best under the posterior (Monte Carlo)."""
        S = np.column_stack([(self.m[b] + rng.normal(size=(n, D)) @ np.linalg.cholesky(np.linalg.inv(self.P[b])).T) @ x
                             for b in ARMS])
        ts = np.bincount(np.argmax(S, 1), minlength=len(ARMS)) / n
        return explore / len(ARMS) + (1 - explore) * ts

    def policy_table(self, rng, explore=0.10):
        return {(s, d, p): self.action_probs(features(s, d, p), rng, explore)
                for s in SOURCES for d in DEVICES for p in PHASES}

    def to_json(self):
        return {"arms": ARMS, "messages": MESSAGES, "default": DEFAULT_ARM,
                "features": {"sources": SOURCES, "devices": DEVICES, "phases": PHASES},
                "mean": {a: self.m[a].tolist() for a in ARMS},
                "precision": {a: self.P[a].tolist() for a in ARMS}}

    @classmethod
    def from_json(cls, d):
        m = cls()
        m.m = {a: np.array(v) for a, v in d["mean"].items()}
        m.P = {a: np.array(v) for a, v in d["precision"].items()}
        return m


# ---------------------------------------------------------------- simulated world
def true_rates():
    """Click-to-apply-start rate for every context x message. Each message answers one doubt,
    so it wins in the contexts where that doubt is common."""
    base = {"search": 0.045, "instagram": 0.022, "tiktok": 0.016, "creator": 0.030, "partner_school": 0.060, "direct": 0.050}
    lift = {  # multiplicative effect of each message by source
        "free_5hrs": {"tiktok": 1.6, "instagram": 1.4, "creator": 1.2},
        "internship": {"search": 1.25, "partner_school": 1.2, "direct": 1.15},
        "no_cs_major": {"tiktok": 1.3, "instagram": 1.25},
        "is_legit": {"search": 1.1, "creator": 1.5},
        "interview_prep": {"search": 1.45, "partner_school": 1.35},
        "waitlist": {},
    }
    rows = []
    for s in SOURCES:
        for d in DEVICES:
            for ph in PHASES:
                for a in ARMS:
                    r = base[s] * lift[a].get(s, 1.0) * (0.8 if d == "mobile" else 1.0)
                    if ph == "closed":
                        r = r * (2.2 if a == "waitlist" else 0.35)
                    elif ph == "closing_soon":
                        r *= 1.3 if a != "waitlist" else 0.6
                    rows.append({"source": s, "device": d, "phase": ph, "arm": a, "rate": min(r, 0.5)})
    return pd.DataFrame(rows)


def visitors(n, day, rng):
    phase = "open" if day < 25 else ("closing_soon" if day < 32 else "closed")
    src = rng.choice(SOURCES, n, p=[.25, .2, .2, .1, .1, .15])
    dev = rng.choice(DEVICES, n, p=[.65, .35])
    return pd.DataFrame({"day": day, "source": src, "device": dev, "phase": phase})


def simulate(days=45, per_day=1500, seed=0, explore=0.10):
    rng = np.random.default_rng(seed)
    R = true_rates().set_index(["source", "device", "phase", "arm"]).rate
    best = R.groupby(level=[0, 1, 2]).max()
    logs = {k: [] for k in ("static", "ab_test", "bandit")}
    model = BayesLogit()
    static_arm = "internship"        # today's site: one message for everyone
    ab_winner = None
    for day in range(days):
        V = visitors(per_day, day, rng)
        # nightly refit on everything the bandit logged so far
        if day > 0 and logs["bandit"]:
            L = pd.concat(logs["bandit"])
            Xl = np.vstack([features(*t) for t in zip(L.source, L.device, L.phase)])
            model.refit(Xl, L.arm.to_numpy(), L.applied.to_numpy())
        if day == 21:   # A/B readout: winner on 3 weeks of equal split
            ab = pd.concat(logs["ab_test"])
            ab_winner = ab.groupby("arm").applied.mean().idxmax()
        table = model.policy_table(rng, explore)
        for pol in logs:
            arms, props, hold = [], [], []
            for t in V.itertuples():
                if pol == "static":
                    a, p, h = static_arm, 1.0, False
                elif pol == "ab_test":
                    a, p, h = (ARMS[rng.integers(len(ARMS))], 1 / len(ARMS), True) if ab_winner is None else (ab_winner, 1.0, False)
                else:
                    pr = table[(t.source, t.device, t.phase)]
                    if rng.random() < explore:          # logged as holdout (uniform random)
                        i = rng.integers(len(ARMS)); h = True
                    else:
                        ts = (pr - explore / len(ARMS)) / (1 - explore)
                        i = rng.choice(len(ARMS), p=ts / ts.sum()); h = False
                    a, p = ARMS[i], float(pr[i])
                arms.append(a); props.append(p); hold.append(h)
            r = R.loc[list(zip(V.source, V.device, V.phase, arms))].to_numpy()
            y = (rng.random(len(V)) < r).astype(int)
            opt = best.loc[list(zip(V.source, V.device, V.phase))].to_numpy()
            logs[pol].append(V.assign(arm=arms, propensity=props, holdout=hold, applied=y, expected=r, best=opt))
    return {k: pd.concat(v, ignore_index=True) for k, v in logs.items()}, model


def summarize(logs):
    rows = []
    for k, L in logs.items():
        rows.append({"policy": {"static": "Static page (one message)", "ab_test": "A/B test, then winner",
                                "bandit": "Adaptive engine (bandit)"}[k],
                     "visitors": len(L), "apply_starts": int(L.applied.sum()),
                     "expected_starts": float(L.expected.sum()),
                     "start_rate": float(L.expected.mean()),
                     "regret_vs_best_possible": float((L.best - L.expected).sum()),
                     "last_2_weeks_rate": float(L[L.day >= L.day.max() - 13].expected.mean())})
    df = pd.DataFrame(rows)
    for ph in PHASES:
        df[f"rate_{ph}"] = [float(L[L.phase == ph].expected.mean()) for L in logs.values()]
    s = df.set_index("policy")
    df["extra_starts_vs_static"] = df.expected_starts - s.loc["Static page (one message)", "expected_starts"]
    df["lift_vs_static_pct"] = 100 * (df.expected_starts / s.loc["Static page (one message)", "expected_starts"] - 1)
    return df.round(4)


def ips_value(L, policy_fn):
    """Offline estimate of a policy's start rate from logged bandit data (self-normalized IPS)."""
    w = np.array([1.0 if policy_fn(r) == r.arm else 0.0 for r in L.itertuples()]) / L.propensity.to_numpy()
    return float((w * L.applied).sum() / w.sum())


def learned_table(model):
    rows = []
    for s in SOURCES:
        for ph in PHASES:
            sc = model.mean_scores(features(s, "mobile", ph))
            a = max(sc, key=sc.get)
            rows.append({"source": s, "phase": ph, "best_message": a, "message": MESSAGES[a],
                         "predicted_start_rate_mobile": 1 / (1 + np.exp(-sc[a]))})
    return pd.DataFrame(rows).round(4)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--refit", help="logged events CSV: source,device,phase,arm,propensity,applied")
    ap.add_argument("--model", default="data/website/model.json")
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--out", default="data/website/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.refit:
        import validate
        try:
            L = validate.website_logs(a.refit, ARMS, SOURCES, DEVICES, PHASES)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        X = np.vstack([features(*t) for t in zip(L.source, L.device, L.phase)])
        m = BayesLogit().refit(X, L.arm.to_numpy(), L.applied.to_numpy())
        Path(a.model).parent.mkdir(parents=True, exist_ok=True)
        Path(a.model).write_text(json.dumps(m.to_json()))
        learned_table(m).to_csv(out / "learned_messages.csv", index=False)
        print(f"model refit on {len(L)} visits -> {a.model}")
        return
    logs, model = simulate(days=a.days)
    summ = summarize(logs)
    # offline check: can holdout + propensities recover the bandit's own final policy value?
    L = logs["bandit"]
    final = lambda r: max(model.mean_scores(features(r.source, r.device, r.phase)).items(), key=lambda kv: kv[1])[0]
    R = true_rates().set_index(["source", "device", "phase", "arm"]).rate
    last = L[L.day >= L.day.max() - 13]
    truth_final = float(np.mean([R[(r.source, r.device, r.phase, final(r))] for r in last.itertuples()]))
    ips = ips_value(last, final)
    summ.to_csv(out / "demo_policy_comparison.csv", index=False)
    pd.DataFrame([{"ips_estimate": ips, "true_value": truth_final}]).to_csv(out / "demo_offline_eval.csv", index=False)
    learned_table(model).to_csv(out / "demo_learned_messages.csv", index=False)
    daily = pd.concat([v.groupby("day").expected.mean().rename(k) for k, v in logs.items()], axis=1).reset_index()
    daily.to_csv(out / "demo_daily_rates.csv", index=False)
    (out / "model.json").write_text(json.dumps(model.to_json()))
    print(summ.to_string(index=False))
    print(f"offline (IPS) estimate of final policy: {ips:.4f}  true: {truth_final:.4f}")
    print(learned_table(model).to_string(index=False))


if __name__ == "__main__":
    main()
