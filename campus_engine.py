"""
Campus Opportunity Engine, v0 (Phase 1, weeks 1-4 of the merged platform).

Builds the campus table from the College Scorecard institution file, then
ranks schools by opportunity = P(good CodePath fit) x CS students reachable.

Fit uses positive-unlabeled (PU) learning (Elkan & Noto, 2008): known
CodePath partners are positives, every other school is *unlabeled* (not a
"no"). We train a classifier partner-vs-unlabeled, estimate c = P(labeled |
positive) on held-out partners, and divide scores by c to get fit probability.

Usage:
    python3 campus_engine.py --scorecard data/Most-Recent-Cohorts-Institution.csv \
                             --partners data/partners_seed.csv --out data/
    python3 campus_engine.py --demo      # runs on synthetic data, no download
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# College Scorecard column names (institution-level file)
COLS = {
    "UNITID": "unitid", "INSTNM": "name", "CITY": "city", "STABBR": "state",
    "LATITUDE": "lat", "LONGITUDE": "lon", "CONTROL": "control",
    "PREDDEG": "pred_degree", "UGDS": "undergrads", "PCTPELL": "pell_share",
    "PAR_ED_PCT_1STGEN": "firstgen_share", "PCIP11": "cs_share", "DISTANCEONLY": "online_only", "UG25ABV": "adult_share",
    "HBCU": "hbcu", "HSI": "hsi", "TRIBAL": "tribal", "AANAPII": "aanapii",
    "PBI": "pbi", "ANNHI": "annhi", "NANTI": "nanti",
}
MSI_FLAGS = ["hbcu", "hsi", "tribal", "aanapii", "pbi", "annhi", "nanti"]
FEATURES = ["log_undergrads", "pell_share", "firstgen_share", "cs_share",
            "msi", "public", "two_year"]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def build_campus_table(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw[[c for c in COLS if c in raw.columns]].rename(columns=COLS)
    for c in df.columns:
        if c not in ("name", "city", "state"):
            df[c] = pd.to_numeric(df[c], errors="coerce")  # handles NULL / PrivacySuppressed
    df = df[df["pred_degree"].isin([1, 2, 3])]       # community colleges often report certificates as predominant
    df = df[df["control"] != 3]                      # CodePath works with public and nonprofit schools
    if "online_only" in df:
        df = df[df["online_only"].fillna(0) == 0]    # CodePath partners are campuses, not online-only schools
    if "adult_share" in df:
        # Schools where 60%+ of undergrads are 25 or older are adult/online-focused (e.g. SNHU, UMGC,
        # Purdue Global). CodePath recruits traditional college students, so they are left out.
        df = df[~(df["adult_share"] >= 0.6)]
    df = df[(df["cs_share"] > 0) & (df["undergrads"] >= 500)]
    df["cs_students"] = (df["cs_share"] * df["undergrads"]).round()
    df["msi"] = (df[[f for f in MSI_FLAGS if f in df]].fillna(0).sum(axis=1) > 0).astype(int)
    df["public"] = (df["control"] == 1).astype(int)
    df["two_year"] = (df["pred_degree"] <= 2).astype(int)
    df["log_undergrads"] = np.log1p(df["undergrads"])
    for c in ("pell_share", "firstgen_share"):
        df[c] = df[c].fillna(df[c].median())
    return df.reset_index(drop=True)


def mark_partners(df: pd.DataFrame, partners: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["partner"] = 0
    if "unitid" in partners and partners["unitid"].notna().any():
        df.loc[df["unitid"].isin(partners["unitid"].dropna().astype(int)), "partner"] = 1
    names = {norm(n) for n in partners["name"].dropna()}
    df.loc[df["name"].map(norm).isin(names), "partner"] = 1
    return df


def pu_fit_scores(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Elkan-Noto PU learning with out-of-fold scores and estimated c."""
    X, s = df[FEATURES].to_numpy(), df["partner"].to_numpy()
    oof = np.zeros(len(df))
    cs = []
    k = min(5, int(s.sum()))
    for tr, te in StratifiedKFold(k, shuffle=True, random_state=seed).split(X, s):
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        m.fit(X[tr], s[tr])
        p = m.predict_proba(X[te])[:, 1]
        oof[te] = p
        if s[te].sum():
            cs.append(p[s[te] == 1].mean())   # c ~ mean score on held-out positives
    c = float(np.mean(cs))
    out = df.copy()
    out["fit_prob"] = np.clip(oof / c, 0, 1)
    # With only a handful of public partners the absolute probability is unstable, so rank on the
    # fit percentile (0-1) and report it as a 0-100 fit score.
    out["fit_score"] = (pd.Series(oof).rank(pct=True).to_numpy() * 100).round(1)
    out["opportunity"] = (out["fit_score"] / 100) * out["cs_students"] * (1 - out["partner"])
    # Plain-English reason: the two features pushing this school's fit up the most
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(X, s)
    coef = m[-1].coef_[0]
    z = m[0].transform(X) * coef
    labels = {"log_undergrads": "large enrollment", "pell_share": "high Pell share",
              "firstgen_share": "many first-gen students", "cs_share": "strong CS program share",
              "msi": "minority-serving institution", "public": "public school", "two_year": "two-year college"}
    zs = m[0].transform(X)
    # A reason only counts if the school is above average on that feature AND the feature raises fit.
    out["why"] = [", ".join(labels[FEATURES[j]] for j in np.argsort(-row)[:2] if row[j] > 0 and zrow[j] > 0)
                  or "similar profile to partners" for row, zrow in zip(z, zs)]
    return out, c


def recovery_check(df: pd.DataFrame, holdout_frac: float = 0.3, seed: int = 1) -> float:
    """Hide some known partners; report the median percentile rank they get."""
    rng = np.random.default_rng(seed)
    pos = np.flatnonzero(df["partner"].to_numpy())
    hide = rng.choice(pos, max(1, int(len(pos) * holdout_frac)), replace=False)
    d = df.copy()
    d.loc[hide, "partner"] = 0
    scored, _ = pu_fit_scores(d)
    return float(scored["fit_score"].iloc[hide].median() / 100)


def demo_data(n: int = 3000, seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    raw = pd.DataFrame({
        "UNITID": np.arange(100000, 100000 + n), "INSTNM": [f"Demo College {i}" for i in range(n)],
        "CITY": "X", "STABBR": rng.choice(["CA", "TX", "NY", "FL", "GA", "NJ"], n),
        "LATITUDE": rng.uniform(25, 45, n), "LONGITUDE": rng.uniform(-120, -75, n),
        "CONTROL": rng.choice([1, 2, 3], n, p=[.5, .35, .15]), "PREDDEG": rng.choice([2, 3], n),
        "UGDS": rng.lognormal(8, 1, n).round(), "PCTPELL": rng.beta(4, 5, n),
        "PAR_ED_PCT_1STGEN": rng.beta(3, 6, n), "PCIP11": rng.beta(1.2, 25, n),
        "HSI": rng.binomial(1, .15, n), "HBCU": rng.binomial(1, .04, n),
    })
    # Hidden "true fit": MSI, high Pell, public, decent CS share
    t = (2 * (raw.HSI | raw.HBCU) + 3 * raw.PCTPELL + (raw.CONTROL == 1) + 20 * raw.PCIP11 - 3.5)
    true_fit = rng.random(n) < 1 / (1 + np.exp(-t))
    labeled = true_fit & (rng.random(n) < 0.08)        # only some good-fit schools are known partners
    return raw, pd.DataFrame({"unitid": raw.UNITID[labeled], "name": raw.INSTNM[labeled]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scorecard")
    ap.add_argument("--partners", default="data/partners_seed.csv")
    ap.add_argument("--out", default="data/")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()

    if a.demo:
        raw, partners = demo_data()
    else:
        raw = pd.read_csv(a.scorecard, low_memory=False, na_values=["NULL", "PrivacySuppressed"])
        partners = pd.read_csv(a.partners)

    campus = mark_partners(build_campus_table(raw), partners)
    print(f"Campus table: {len(campus):,} schools with CS programs; {campus.partner.sum()} known partners matched")
    scored, c = pu_fit_scores(campus)
    print(f"Estimated c = P(listed | good fit) = {c:.2f}")
    print(f"Recovery check: hidden partners land at median percentile {recovery_check(campus):.0%}")

    out = Path(a.out)
    out.mkdir(exist_ok=True, parents=True)
    tag = "demo_" if a.demo else ""
    campus.to_csv(out / f"{tag}campus_table.csv", index=False)
    top = scored[scored.partner == 0].sort_values("opportunity", ascending=False)
    cols = ["unitid", "name", "city", "state", "lat", "lon", "cs_students", "pell_share", "msi", "two_year", "public", "fit_score", "opportunity", "why"]
    top[cols].head(100).to_csv(out / f"{tag}top_targets.csv", index=False)
    show = ["name", "state", "cs_students", "fit_score", "opportunity", "why"]
    scored[cols + ["partner"]].to_csv(out / f"{tag}all_scored.csv", index=False)
    # Mission list: CodePath focuses on MSIs and lower-income students, so a second list keeps
    # only minority-serving schools or schools where at least 40% of students get Pell grants.
    mission = top[(top["msi"] == 1) | (top["pell_share"] >= 0.40)]
    mission[cols].head(100).to_csv(out / f"{tag}top_targets_mission.csv", index=False)
    print("\nMission list (MSI or 40%+ Pell):")
    print(mission[show].head(15).to_string(index=False, float_format=lambda x: f"{x:.0f}"))
    show = ["name", "state", "cs_students", "fit_score", "opportunity", "why"]
    print(top[show].head(15).to_string(index=False, float_format=lambda x: f"{x:.0f}"))
    # State clusters: where high-opportunity schools concentrate (regional-deal candidates)
    by_state = (top.head(200).groupby("state")
                .agg(schools=("name", "count"), cs_students=("cs_students", "sum"), opportunity=("opportunity", "sum"))
                .sort_values("opportunity", ascending=False))
    by_state.to_csv(out / f"{tag}state_clusters.csv")
    print("\nTop states for a regional deal:\n", by_state.head(8).round(0).to_string())


if __name__ == "__main__":
    main()
