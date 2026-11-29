"""
Blind test of the campus model on partners we found later.

The first model (Nov 26) was trained on 11 partners. On Nov 29 we found 3 more in public
sources (Florida Memorial, Florida Atlantic, Delaware State). This script retrains on the
original 11 only, then reports where the 3 later-found partners landed: a test on schools the
model had never been told about.

  python3 blind_test.py --scorecard raw/Most-Recent-Cohorts-Institution.csv
"""
import argparse
from pathlib import Path

import pandas as pd

import campus_engine as ce

ORIGINAL = 12      # first 12 rows of partners_seed.csv = the Nov 26 list (11 matched)


def run(raw, partners, boot=10):
    partners = partners[~partners.get("confidence", pd.Series("", index=partners.index)).astype(str).str.startswith("low")]
    old, new = partners.iloc[:ORIGINAL], partners.iloc[ORIGINAL:]
    campus = ce.mark_partners(ce.build_campus_table(raw), old)
    s, _ = ce.pu_fit_scores(campus, boot=boot)
    s["size_percentile"] = (s.cs_students_eb.rank(pct=True) * 100).round(1)
    targets = s[s.partner == 0].sort_values("opportunity", ascending=False).reset_index(drop=True)
    rows = []
    for n in new["name"]:
        hit = s[s["name"].map(ce.norm) == ce.norm(n)]
        if hit.empty:
            continue
        r = hit.iloc[0]
        rows.append({"partner_found_later": r["name"], "fit_score": r.fit_score, "size_percentile": r.size_percentile,
                     "fit_minus_size": round(r.fit_score - r.size_percentile, 1),
                     "target_list_rank": int(targets.index[targets.unitid == r.unitid][0]) + 1,
                     "schools_ranked": len(targets), "why": r.why})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scorecard", default="raw/Most-Recent-Cohorts-Institution.csv")
    ap.add_argument("--partners", default="data/partners_seed.csv")
    ap.add_argument("--out", default="data/")
    a = ap.parse_args()
    raw = pd.read_csv(a.scorecard, low_memory=False, na_values=["NULL", "PrivacySuppressed"])
    res = run(raw, pd.read_csv(a.partners))
    res.to_csv(Path(a.out) / "new_partner_blind_test.csv", index=False)
    print(res.drop(columns="why").to_string(index=False))
