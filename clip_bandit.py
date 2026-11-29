"""
Clip learning loop: which approved clips (and which student doubts) actually bring in sign-ups.

Each approved clip carries a UTM-tagged link (cut_clips.py). Every week the social team records
views and sign-ups per clip. A Bayesian multi-armed bandit (Thompson sampling, Beta-Binomial on
sign-ups per view) then splits next week's promotion (boosted posts, story re-shares, creator
re-posts) toward the clips most likely to be best, while still giving newer clips a chance.

It also rolls results up by doubt, which answers the strategic question: which doubt, once
answered, converts students?

--demo simulates 9 clips over 10 weeks with known sign-up rates and compares the bandit with
promoting every clip equally. Real input: templates/clip_performance_template.csv.

Usage
  python3 clip_bandit.py --demo --out data/clips/
  python3 clip_bandit.py --performance clip_performance.csv --slots 20 --out data/clips/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DEMO_CLIPS = [  # clip, doubt, true sign-ups per 1,000 views
    ("time_a", "time", 2.6), ("time_b", "time", 2.0), ("get_in_a", "get_in", 3.4), ("free_a", "free", 4.2),
    ("free_b", "free", 3.1), ("what_a", "what", 1.6), ("ai_course_a", "ai_course", 3.8), ("jobs_new", "jobs", 4.8),
    ("non_cs_new", "non_cs", 2.9)]


def posterior(perf, prior_a=1.0, prior_b=400.0):
    """Beta posterior per clip. The prior (mean 2.5 per 1,000 views) is weak: worth 400 views."""
    g = perf.groupby(["clip_id", "doubt_id"], as_index=False)[["views", "signups"]].sum()
    g["a"] = prior_a + g.signups
    g["b"] = prior_b + g.views - g.signups
    g["signups_per_1000_views"] = 1000 * g.a / (g.a + g.b)
    return g


def thompson_allocation(post, slots, draws=4000, seed=0):
    rng = np.random.default_rng(seed)
    S = rng.beta(post.a.to_numpy()[None, :], post.b.to_numpy()[None, :], size=(draws, len(post)))
    p_best = np.bincount(S.argmax(1), minlength=len(post)) / draws
    lo, hi = np.quantile(S, [.05, .95], axis=0) * 1000
    out = post.assign(prob_best=p_best, low90=lo, high90=hi)
    raw = p_best * slots
    alloc = np.floor(raw).astype(int)
    for i in np.argsort(-(raw - alloc))[: slots - alloc.sum()]:
        alloc[i] += 1
    out["promotion_slots_next_week"] = alloc
    return out.sort_values("prob_best", ascending=False)


def by_doubt(post, draws=4000, seed=1):
    rng = np.random.default_rng(seed)
    g = post.groupby("doubt_id")[["views", "signups"]].sum().reset_index()
    S = rng.beta(1 + g.signups.to_numpy()[None, :], 400 + (g.views - g.signups).to_numpy()[None, :], size=(draws, len(g)))
    g["signups_per_1000_views"] = 1000 * (1 + g.signups) / (401 + g.views)
    g["prob_best_doubt"] = np.bincount(S.argmax(1), minlength=len(g)) / draws
    return g.sort_values("signups_per_1000_views", ascending=False)


def simulate(weeks=10, slots=20, views_per_slot=2500, base_views=1500, seed=0):
    rng = np.random.default_rng(seed)
    clips = pd.DataFrame(DEMO_CLIPS, columns=["clip_id", "doubt_id", "rate"])
    res = {}
    for policy in ("equal", "bandit"):
        logs = []
        for w in range(1, weeks + 1):
            if policy == "equal" or not logs:
                alloc = np.full(len(clips), slots // len(clips)); alloc[: slots - alloc.sum()] += 1
            else:
                post = posterior(pd.concat(logs))
                a = thompson_allocation(post, slots, seed=w).set_index("clip_id").promotion_slots_next_week
                alloc = a.reindex(clips.clip_id).fillna(0).astype(int).to_numpy()
            views = rng.poisson(base_views + alloc * views_per_slot)
            sign = rng.binomial(views, clips.rate.to_numpy() / 1000)
            logs.append(pd.DataFrame({"clip_id": clips.clip_id, "doubt_id": clips.doubt_id, "week": w,
                                      "views": views, "signups": sign, "slots": alloc}))
        res[policy] = pd.concat(logs, ignore_index=True)
    return res, clips


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true"); ap.add_argument("--performance")
    ap.add_argument("--slots", type=int, default=20); ap.add_argument("--out", default="data/clips/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.performance:
        import validate
        try:
            perf = validate.clip_performance(a.performance)
        except validate.InputError as e:
            print(e); raise SystemExit("Input check failed. Nothing was written.")
        post = posterior(perf)
        thompson_allocation(post, a.slots).round(4).to_csv(out / "clip_allocation.csv", index=False)
        by_doubt(post).round(4).to_csv(out / "doubt_conversion.csv", index=False)
        print(thompson_allocation(post, a.slots).round(3).to_string(index=False))
        return
    res, clips = simulate(slots=a.slots)
    comp = pd.DataFrame([{"policy": {"equal": "Promote every clip equally", "bandit": "Bandit (Thompson sampling)"}[k],
                          "views": int(v.views.sum()), "signups": int(v.signups.sum()),
                          "signups_per_1000_views": 1000 * v.signups.sum() / v.views.sum()} for k, v in res.items()])
    comp["extra_signups_vs_equal"] = comp.signups - comp.signups.iloc[0]
    post = posterior(res["bandit"])
    alloc = thompson_allocation(post, a.slots).merge(clips[["clip_id", "rate"]].rename(columns={"rate": "true_rate"}), on="clip_id")
    weekly = res["bandit"].pivot(index="week", columns="clip_id", values="slots").reset_index()
    comp.round(3).to_csv(out / "demo_bandit_vs_equal.csv", index=False)
    alloc.round(4).to_csv(out / "demo_clip_allocation.csv", index=False)
    by_doubt(post).round(4).to_csv(out / "demo_doubt_conversion.csv", index=False)
    weekly.to_csv(out / "demo_weekly_slots.csv", index=False)
    print(comp.round(3).to_string(index=False)); print(alloc.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
