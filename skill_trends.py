"""
Skills radar, trend layer: flags skills whose demand shifts sharply, not just slow drift.

Each run of skills_radar.py is saved as a dated snapshot (skill, postings mentioning it, total
postings). For every skill, the weekly share is treated as binomial and binary segmentation
finds change points: a split is kept only if the likelihood gain beats a BIC penalty, and each
segment needs at least 3 weeks. Output: the latest change per skill (when, from what share to
what share, up or down), so the curriculum and marketing teams hear about "AI agents jumped from
8% to 19% of postings in March" the week it happens.

Usage
  python3 skill_trends.py --snapshot              # save today's skills_overall.csv into data/skills_history/
  python3 skill_trends.py --history data/skills_history --out data/   # detect changes once 6+ snapshots exist
  python3 skill_trends.py --demo --out data/                          # 26 synthetic weeks with known jumps
"""
import argparse
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd


def binom_ll(k, n):
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = k.sum() / max(n.sum(), 1)
    if p <= 0 or p >= 1:
        return 0.0
    return float((k * np.log(p) + (n - k) * np.log(1 - p)).sum())


def segment(k, n, min_len=3, penalty=None):
    """Binary segmentation on a binomial series. Returns sorted change indices (start of new segment)."""
    T = len(k)
    penalty = 2.0 * np.log(max(n.sum(), 2)) if penalty is None else penalty   # BIC-style, 1 extra parameter
    cps = []

    def rec(a, b):
        best, bi = 0.0, None
        whole = binom_ll(k[a:b], n[a:b])
        for i in range(a + min_len, b - min_len + 1):
            g = binom_ll(k[a:i], n[a:i]) + binom_ll(k[i:b], n[i:b]) - whole
            if g > best:
                best, bi = g, i
        if bi is not None and 2 * best > penalty:
            cps.append(bi); rec(a, bi); rec(bi, b)

    rec(0, T)
    return sorted(cps)


def detect(hist):
    """hist: date, skill, postings_with_skill, total_postings."""
    rows = []
    for skill, g in hist.sort_values("date").groupby("skill"):
        k, n = g.postings_with_skill.to_numpy(), g.total_postings.to_numpy()
        dates = g.date.to_numpy()
        cps = segment(k, n)
        share_now = k[-4:].sum() / max(n[-4:].sum(), 1)
        r = {"skill": skill, "weeks": len(g), "share_latest_4wk": share_now, "changes": len(cps)}
        if cps:
            c = cps[-1]
            prev = cps[-2] if len(cps) > 1 else 0
            before = k[prev:c].sum() / n[prev:c].sum(); after = k[c:].sum() / n[c:].sum()
            r.update({"last_change_date": str(pd.Timestamp(dates[c]).date()), "share_before": before, "share_after": after,
                      "direction": "rising" if after > before else "falling"})
        rows.append(r)
    out = pd.DataFrame(rows)
    if "direction" in out:
        out["jump_pts"] = (out.share_after - out.share_before) * 100
        out = out.sort_values("jump_pts", key=lambda s: -s.abs().fillna(0))
    return out.round(4)


def snapshot(skills_overall="data/skills_overall.csv", postings="data/skills_postings.csv", folder="data/skills_history"):
    so = pd.read_csv(skills_overall); n = len(pd.read_csv(postings))
    d = dt.date.today().isoformat()
    snap = pd.DataFrame({"date": d, "skill": so.skills, "postings_with_skill": (so.share * n).round().astype(int),
                         "total_postings": n})
    Path(folder).mkdir(parents=True, exist_ok=True)
    snap.to_csv(Path(folder) / f"{d}.csv", index=False)
    return snap


def demo_history(weeks=26, seed=0):
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2026-06-01")
    truth = {"AI agents / LLM apps": (0.08, 0.19, 17), "Python": (0.75, 0.75, None), "Java": (0.47, 0.40, 12),
             "Cloud (AWS/GCP/Azure)": (0.30, 0.30, None), "Cybersecurity basics": (0.12, 0.17, 20)}
    rows = []
    for w in range(weeks):
        n = int(rng.integers(220, 300))
        for s, (a, b, c) in truth.items():
            p = b if (c is not None and w >= c) else a
            rows.append({"date": (start + pd.Timedelta(weeks=w)).date().isoformat(), "skill": s,
                         "postings_with_skill": int(rng.binomial(n, p)), "total_postings": n})
    return pd.DataFrame(rows), truth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshot", action="store_true"); ap.add_argument("--history"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--out", default="data/")
    a = ap.parse_args()
    if a.snapshot:
        print(f"saved {len(snapshot())} skills"); return
    if a.history:
        files = sorted(Path(a.history).glob("*.csv"))
        hist = pd.concat([pd.read_csv(f) for f in files]) if files else pd.DataFrame()
        if hist.empty or hist.date.nunique() < 6:
            print(f"{hist.date.nunique() if not hist.empty else 0} snapshot(s) so far; change detection needs 6+ weeks.")
            return
        res, name = detect(hist), "skill_trends.csv"
    else:
        hist, truth = demo_history()
        res, name = detect(hist), "demo_skill_trends.csv"
        hist.to_csv(Path(a.out) / "demo_skill_history.csv", index=False)
    res.to_csv(Path(a.out) / name, index=False)
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
