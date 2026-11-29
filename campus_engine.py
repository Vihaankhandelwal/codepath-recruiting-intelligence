"""
Campus Opportunity Engine, v2 (Phase 2 of the merged platform).

Builds the campus table from the College Scorecard institution file and ranks
schools by opportunity = fit score x CS students reachable.

What v2 adds over v1:
  * Minority-serving status from enrollment shares, not only Scorecard's MSI flags
    (those flags are blank for many schools, e.g. FIU and Miami Dade show no HSI flag).
    HSI-eligible = 25%+ Hispanic undergrads; PBI-eligible = 40%+ Black undergrads.
  * Small-school correction: a school's CS share is shrunk toward its state's average with
    an empirical-Bayes beta-binomial model, so a 600-student college with 20 CS majors is
    not over- or under-rated (hierarchical partial pooling by state).
  * Stability: the positive-unlabeled (PU) fit model is refit on 40 bootstrap samples, giving
    a range for every school's fit score and a "stable" flag for schools that stay in the top 100.
  * Plain-English reasons with numbers ("Hispanic-serving, 61% Pell, 1,240 CS students").
  * Metro clusters: nearby high-opportunity schools grouped with DBSCAN (haversine distance),
    for regional or state-system deals.
  * A HubSpot import file of target accounts.

Fit uses PU learning (Elkan & Noto, 2008): known CodePath partners are positives, every other
school is unlabeled (not a "no").

Usage:
    python3 campus_engine.py --scorecard raw/Most-Recent-Cohorts-Institution.csv \
                             --partners data/partners_seed.csv --out data/
    python3 campus_engine.py --demo      # synthetic data, no download
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

COLS = {
    "UNITID": "unitid", "INSTNM": "name", "CITY": "city", "STABBR": "state", "INSTURL": "url",
    "LATITUDE": "lat", "LONGITUDE": "lon", "CONTROL": "control",
    "PREDDEG": "pred_degree", "UGDS": "undergrads", "PCTPELL": "pell_share",
    "PAR_ED_PCT_1STGEN": "firstgen_share", "PCIP11": "cs_share", "DISTANCEONLY": "online_only",
    "UG25ABV": "adult_share", "UGDS_HISP": "hisp_share", "UGDS_BLACK": "black_share",
    "UGDS_AIAN": "aian_share", "UGDS_NHPI": "nhpi_share", "UGDS_ASIAN": "asian_share",
    "HBCU": "hbcu", "HSI": "hsi", "TRIBAL": "tribal", "AANAPII": "aanapii",
    "PBI": "pbi", "ANNHI": "annhi", "NANTI": "nanti",
}
MSI_FLAGS = ["hbcu", "hsi", "tribal", "aanapii", "pbi", "annhi", "nanti"]
FEATURES = ["log_undergrads", "pell_share", "firstgen_share", "cs_share_eb",
            "msi", "public", "two_year"]
N_BOOT = 40


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def build_campus_table(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw[[c for c in COLS if c in raw.columns]].rename(columns=COLS)
    for c in df.columns:
        if c not in ("name", "city", "state", "url"):
            df[c] = pd.to_numeric(df[c], errors="coerce")  # handles NULL / PrivacySuppressed
    df = df[df["pred_degree"].isin([1, 2, 3])]       # community colleges often report certificates as predominant
    df = df[df["control"] != 3]                      # CodePath works with public and nonprofit schools
    if "online_only" in df:
        df = df[df["online_only"].fillna(0) == 0]    # campuses, not online-only schools
    if "adult_share" in df:
        df = df[~(df["adult_share"] >= 0.6)]         # adult/online-focused schools left out
    df = df[(df["cs_share"] > 0) & (df["undergrads"] >= 500)].copy()
    df["cs_students"] = (df["cs_share"] * df["undergrads"]).round()
    flags = df[[f for f in MSI_FLAGS if f in df]].fillna(0).sum(axis=1) > 0
    # Enrollment-based eligibility (federal thresholds): HSI 25%+ Hispanic, PBI 40%+ Black,
    # AANAPISI 10%+ Asian American / Pacific Islander, tribal/native-serving 20%+ AI/AN or NH/PI.
    sh = lambda c: df[c].fillna(0) if c in df else pd.Series(0.0, index=df.index)
    df["hsi_elig"] = (sh("hisp_share") >= 0.25).astype(int)
    df["pbi_elig"] = (sh("black_share") >= 0.40).astype(int)
    df["aanapisi_elig"] = ((sh("asian_share") + sh("nhpi_share")) >= 0.10).astype(int)
    df["native_elig"] = ((sh("aian_share") + sh("nhpi_share")) >= 0.20).astype(int)
    df["msi"] = (flags | (df[["hsi_elig", "pbi_elig", "native_elig"]].sum(axis=1) > 0)).astype(int)
    df["public"] = (df["control"] == 1).astype(int)
    df["two_year"] = (df["pred_degree"] <= 2).astype(int)
    df["log_undergrads"] = np.log1p(df["undergrads"])
    for c in ("pell_share", "firstgen_share"):
        df[c] = df[c].fillna(df[c].median())
    df = eb_shrink_cs_share(df)
    return df.reset_index(drop=True)


def eb_shrink_cs_share(df: pd.DataFrame) -> pd.DataFrame:
    """Empirical-Bayes beta-binomial shrinkage of CS share toward the state's average.

    Each state gets a Beta(a, b) prior fit by method of moments to its schools' CS shares;
    states with fewer than 8 schools borrow the national prior. The posterior mean
    (cs_students + a) / (undergrads + a + b) pulls small schools toward their state's
    typical share and leaves big schools almost unchanged."""
    def beta_mom(p):
        m, v = p.mean(), p.var()
        v = max(v, 1e-6)
        k = max(m * (1 - m) / v - 1, 2.0)
        return m * k, (1 - m) * k
    a0, b0 = beta_mom(df["cs_share"])
    priors = {}
    for st, g in df.groupby("state"):
        priors[st] = beta_mom(g["cs_share"]) if len(g) >= 8 else (a0, b0)
    a = df["state"].map(lambda s: priors[s][0])
    b = df["state"].map(lambda s: priors[s][1])
    df["cs_share_eb"] = (df["cs_students"] + a) / (df["undergrads"] + a + b)
    df["cs_students_eb"] = (df["cs_share_eb"] * df["undergrads"]).round()
    return df


def mark_partners(df: pd.DataFrame, partners: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["partner"] = 0
    if "unitid" in partners and partners["unitid"].notna().any():
        df.loc[df["unitid"].isin(partners["unitid"].dropna().astype(int)), "partner"] = 1
    names = {norm(n) for n in partners["name"].dropna()}
    df.loc[df["name"].map(norm).isin(names), "partner"] = 1
    return df


def _model():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=0.5))


def oof_scores(X, s, seed=0):
    oof = np.zeros(len(s))
    k = max(2, min(5, int(s.sum())))
    for tr, te in StratifiedKFold(k, shuffle=True, random_state=seed).split(X, s):
        oof[te] = _model().fit(X[tr], s[tr]).predict_proba(X[te])[:, 1]
    return oof


def pu_fit_scores(df: pd.DataFrame, seed: int = 0, boot: int = N_BOOT):
    """Elkan-Noto PU learning, out-of-fold scores, plus bootstrap ranges."""
    X, s = df[FEATURES].to_numpy(), df["partner"].to_numpy()
    oof = oof_scores(X, s, seed)
    c = float(oof[s == 1].mean()) if s.sum() else 1.0
    out = df.copy()
    out["fit_prob"] = np.clip(oof / c, 0, 1)
    out["fit_score"] = (pd.Series(oof).rank(pct=True).to_numpy() * 100).round(1)
    out["opportunity"] = (out["fit_score"] / 100) * out["cs_students_eb"] * (1 - out["partner"])

    # Bootstrap: resample schools (positives always kept), refit, rescore everyone.
    rng = np.random.default_rng(seed + 7)
    pos, unl = np.flatnonzero(s == 1), np.flatnonzero(s == 0)
    pct = np.zeros((boot, len(df)))
    top100 = np.zeros(len(df))
    for i in range(boot):
        idx = np.concatenate([rng.choice(pos, len(pos), replace=True), rng.choice(unl, len(unl), replace=True)])
        if s[idx].sum() < 2:
            idx = np.concatenate([pos, idx])
        p = _model().fit(X[idx], s[idx]).predict_proba(X)[:, 1]
        pct[i] = pd.Series(p).rank(pct=True).to_numpy() * 100
        opp = pct[i] / 100 * out["cs_students_eb"].to_numpy() * (1 - s)
        top100[np.argsort(-opp)[:100]] += 1
    out["fit_low"] = np.percentile(pct, 10, axis=0).round(1)
    out["fit_high"] = np.percentile(pct, 90, axis=0).round(1)
    out["top100_share"] = (top100 / boot).round(2)
    out["stable"] = (out["top100_share"] >= 0.8).astype(int)
    out["why"] = [reason(r) for r in out.itertuples()]
    return out, c


LABELS = {"log_undergrads": "Size (undergraduates)", "pell_share": "Pell share", "firstgen_share": "First-generation share",
          "cs_share_eb": "CS share of graduates", "msi": "Minority-serving", "public": "Public", "two_year": "Two-year college"}


def explain_fit(df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Exact per-school explanation of the fit model.

    The model is a logistic regression on standardized traits, so its log-odds split exactly into one term per trait:
    coef_k * (x_k - mean_k) / sd_k, measured against the average college (this is the exact SHAP value for a linear
    model with independent features). The published scores are out-of-fold, so this uses one model fit on all schools;
    the Spearman correlation between its log-odds and the published score is returned to show how close they are."""
    X, s = df[FEATURES].to_numpy(), df["partner"].to_numpy()
    m = _model().fit(X, s)
    sc, lr = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
    contrib = ((X - sc.mean_) / sc.scale_) * lr.coef_[0]
    out = pd.DataFrame(contrib, columns=[f"c_{f}" for f in FEATURES]).round(3)
    out.insert(0, "unitid", df["unitid"].to_numpy())
    logit = contrib.sum(axis=1) + lr.intercept_[0]
    rho = pd.Series(logit).corr(pd.Series(df["fit_score"].to_numpy()), method="spearman") if "fit_score" in df else float("nan")
    return out, float(rho)


def reason(r) -> str:
    """Plain-English reason with numbers, for the partnerships team."""
    bits = []
    if r.hsi_elig:
        bits.append(f"Hispanic-serving ({r.hisp_share:.0%} Hispanic)" if not pd.isna(getattr(r, "hisp_share", np.nan)) else "Hispanic-serving")
    if getattr(r, "hbcu", 0) == 1:
        bits.append("HBCU")
    elif r.pbi_elig:
        bits.append(f"predominantly Black ({r.black_share:.0%})")
    if r.native_elig:
        bits.append("Native-serving")
    if r.pell_share >= 0.40:
        bits.append(f"{r.pell_share:.0%} Pell")
    bits.append(f"~{int(r.cs_students_eb):,} CS students")
    bits.append(("public" if r.public else "nonprofit") + (" 2-year" if r.two_year else " 4-year"))
    bits.append("already a partner" if r.partner else "no CodePath partnership yet")
    return ", ".join(bits)


def recovery_check(df: pd.DataFrame, holdout_frac: float = 0.3, repeats: int = 20, features=None) -> dict:
    """Hide some known partners and see where they rank. Repeated over 20 random splits."""
    feats = features or FEATURES
    pos = np.flatnonzero(df["partner"].to_numpy())
    meds, opp = [], []
    size = df["cs_students_eb"].to_numpy() if "cs_students_eb" in df else np.ones(len(df))
    for seed in range(repeats):
        rng = np.random.default_rng(seed)
        hide = rng.choice(pos, max(1, int(len(pos) * holdout_frac)), replace=False)
        s = df["partner"].to_numpy().copy()
        s[hide] = 0
        fit = pd.Series(oof_scores(df[feats].to_numpy(), s, seed)).rank(pct=True).to_numpy()
        meds.append(np.median(fit[hide]))
        opp.append(np.median(pd.Series(fit * size).rank(pct=True).to_numpy()[hide]))   # what the target list ranks by
    return {"median": float(np.median(meds)), "p10": float(np.percentile(meds, 10)), "p90": float(np.percentile(meds, 90)),
            "median_opportunity": float(np.median(opp))}


def baseline_check(df: pd.DataFrame, col: str, holdout_frac: float = 0.3, repeats: int = 20) -> dict:
    """Same hidden-partner test for a simple one-column ranking (e.g. 'biggest CS programs first'),
    so the model can be compared with what a person would do by hand. Random ranking scores 50%."""
    pos = np.flatnonzero(df["partner"].to_numpy())
    pct = df[col].rank(pct=True).to_numpy()
    meds = []
    for seed in range(repeats):
        hide = np.random.default_rng(seed).choice(pos, max(1, int(len(pos) * holdout_frac)), replace=False)
        meds.append(np.median(pct[hide]))
    return {"median": float(np.median(meds)), "p10": float(np.percentile(meds, 10)), "p90": float(np.percentile(meds, 90))}


def leave_one_out_check(df: pd.DataFrame, seeds: int = 5) -> pd.DataFrame:
    """Hide each known partner on its own and record its fit percentile next to its CS-size
    percentile. Shows where the fit score helps most: smaller schools that size alone ranks low."""
    pos = np.flatnonzero(df["partner"].to_numpy())
    size_pct = df["cs_students_eb"].rank(pct=True).to_numpy()
    rows = []
    for i in pos:
        s = df["partner"].to_numpy().copy(); s[i] = 0
        f = [pd.Series(oof_scores(df[FEATURES].to_numpy(), s, seed)).rank(pct=True).iloc[i] for seed in range(seeds)]
        rows.append({"partner": df["name"].iloc[i], "fit_percentile_when_hidden": round(float(np.mean(f)) * 100, 1),
                     "cs_size_percentile": round(float(size_pct[i]) * 100, 1)})
    out = pd.DataFrame(rows)
    out["fit_minus_size"] = (out.fit_percentile_when_hidden - out.cs_size_percentile).round(1)
    return out.sort_values("cs_size_percentile").reset_index(drop=True)


def metro_clusters(top: pd.DataFrame, km: float = 35, min_schools: int = 3) -> pd.DataFrame:
    """Group nearby high-opportunity schools (DBSCAN on great-circle distance)."""
    d = top.dropna(subset=["lat", "lon"]).copy()
    lab = DBSCAN(eps=km / 6371.0, min_samples=min_schools, metric="haversine").fit_predict(np.radians(d[["lat", "lon"]]))
    d["cluster"] = lab
    d = d[d.cluster >= 0]
    rows = []
    for cid, g in d.groupby("cluster"):
        g = g.sort_values("opportunity", ascending=False)
        city = g.iloc[0]["city"] + ", " + g.iloc[0]["state"]
        rows.append({"cluster": f"{city} area", "states": "/".join(sorted(g.state.unique())), "schools": len(g),
                     "cs_students": int(g.cs_students_eb.sum()), "opportunity": round(g.opportunity.sum(), 1),
                     "msi_schools": int(g.msi.sum()), "lat": g.lat.mean(), "lon": g.lon.mean(),
                     "members": "; ".join(g.name.head(8))})
    cols = ["cluster", "states", "schools", "cs_students", "opportunity", "msi_schools", "lat", "lon", "members"]
    return pd.DataFrame(rows, columns=cols).sort_values("opportunity", ascending=False).reset_index(drop=True)


def hubspot_export(top: pd.DataFrame) -> pd.DataFrame:
    """Columns map to HubSpot company properties; the last six are custom properties to create once."""
    def domain(u):
        u = str(u or "").lower().strip()
        u = re.sub(r"^https?://", "", u).split("/")[0]
        return re.sub(r"^www\.", "", u) if "." in u else ""
    return pd.DataFrame({
        "Company name": top["name"], "Company Domain Name": top["url"].map(domain) if "url" in top else "",
        "City": top["city"], "State/Region": top["state"], "Country/Region": "United States",
        "Industry": "Higher Education", "Type": "Prospect",
        "IPEDS Unit ID": top["unitid"], "CodePath fit score": top["fit_score"],
        "CS students (est.)": top["cs_students_eb"].astype(int), "Opportunity score": top["opportunity"].round(1),
        "Mission list": np.where((top["msi"] == 1) | (top["pell_share"] >= 0.40), "Yes", "No"),
        "Why this school": top["why"],
    })


def demo_data(n: int = 3000, seed: int = 0):
    rng = np.random.default_rng(seed)
    raw = pd.DataFrame({
        "UNITID": np.arange(100000, 100000 + n), "INSTNM": [f"Demo College {i}" for i in range(n)],
        "CITY": "X", "STABBR": rng.choice(["CA", "TX", "NY", "FL", "GA", "NJ"], n),
        "LATITUDE": rng.uniform(25, 45, n), "LONGITUDE": rng.uniform(-120, -75, n),
        "CONTROL": rng.choice([1, 2, 3], n, p=[.5, .35, .15]), "PREDDEG": rng.choice([2, 3], n),
        "UGDS": rng.lognormal(8, 1, n).round(), "PCTPELL": rng.beta(4, 5, n),
        "PAR_ED_PCT_1STGEN": rng.beta(3, 6, n), "PCIP11": rng.beta(1.2, 25, n),
        "UGDS_HISP": rng.beta(1.5, 5, n), "UGDS_BLACK": rng.beta(1, 8, n),
    })
    t = (2 * (raw.UGDS_HISP > .25) + 3 * raw.PCTPELL + (raw.CONTROL == 1) + 20 * raw.PCIP11 - 3.5)
    true_fit = rng.random(n) < 1 / (1 + np.exp(-t))
    labeled = true_fit & (rng.random(n) < 0.08)
    return raw, pd.DataFrame({"unitid": raw.UNITID[labeled], "name": raw.INSTNM[labeled]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scorecard")
    ap.add_argument("--partners", default="data/partners_seed.csv")
    ap.add_argument("--out", default="data/")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--include-old-partners", action="store_true",
                    help="also train on partners only reported in older sources (confidence 'low')")
    a = ap.parse_args()

    if a.demo:
        raw, partners = demo_data()
    else:
        raw = pd.read_csv(a.scorecard, low_memory=False, na_values=["NULL", "PrivacySuppressed"])
        partners = pd.read_csv(a.partners)
        if "confidence" in partners and not a.include_old_partners:
            partners = partners[~partners["confidence"].astype(str).str.startswith("low")]

    campus = mark_partners(build_campus_table(raw), partners)
    print(f"Campus table: {len(campus):,} schools with CS programs; {campus.partner.sum()} known partners matched; "
          f"{campus.msi.sum():,} minority-serving")
    scored, c = pu_fit_scores(campus)
    v1 = ["log_undergrads", "pell_share", "firstgen_share", "cs_share", "msi", "public", "two_year"]
    rc2, rc1 = recovery_check(campus), recovery_check(campus, features=v1)
    bl = baseline_check(campus, "cs_students_eb")
    print(f"Recovery check (hidden partners' median percentile, 20 splits): v2 {rc2['median']:.0%} "
          f"[{rc2['p10']:.0%}-{rc2['p90']:.0%}] vs raw CS share {rc1['median']:.0%}; "
          f"fit x size {rc2['median_opportunity']:.0%}; baseline 'biggest CS program first' {bl['median']:.0%}; random 50%")

    out = Path(a.out)
    out.mkdir(exist_ok=True, parents=True)
    tag = "demo_" if a.demo else ""
    loo = leave_one_out_check(campus)
    loo.to_csv(out / f"{tag}partner_recovery_by_school.csv", index=False)
    small = loo[loo.cs_size_percentile < 90]
    print(f"Each partner hidden alone: smaller partners ({len(small)}) rank {small.fit_minus_size.mean():+.1f} pts higher "
          f"on fit than on CS size; larger ones {loo[loo.cs_size_percentile >= 90].fit_minus_size.mean():+.1f}")
    cols = ["unitid", "name", "city", "state", "lat", "lon", "cs_students", "cs_students_eb", "pell_share", "msi",
            "hsi_elig", "pbi_elig", "two_year", "public", "fit_score", "fit_low", "fit_high", "top100_share",
            "stable", "opportunity", "why"]
    scored[cols + ["partner"]].to_csv(out / f"{tag}all_scored.csv", index=False)
    expl, rho = explain_fit(scored)
    expl.to_csv(out / f"{tag}fit_explanations.csv", index=False)
    print(f"Per-school explanations written; full-data model vs published score: Spearman {rho:.3f}")
    top = scored[scored.partner == 0].sort_values("opportunity", ascending=False)
    top[cols].head(100).to_csv(out / f"{tag}top_targets.csv", index=False)
    mission = top[(top["msi"] == 1) | (top["pell_share"] >= 0.40)]
    mission[cols].head(100).to_csv(out / f"{tag}top_targets_mission.csv", index=False)
    hubspot_export(pd.concat([top.head(100), mission.head(100)]).drop_duplicates("unitid")).to_csv(
        out / f"{tag}hubspot_import.csv", index=False)
    by_state = (top.head(200).groupby("state")
                .agg(schools=("name", "count"), cs_students=("cs_students_eb", "sum"), opportunity=("opportunity", "sum"))
                .sort_values("opportunity", ascending=False))
    by_state.to_csv(out / f"{tag}state_clusters.csv")
    clusters = metro_clusters(top.head(300))
    clusters.to_csv(out / f"{tag}metro_clusters.csv", index=False)
    pd.DataFrame([{"metric": "schools", "value": len(campus)}, {"metric": "partners_matched", "value": int(campus.partner.sum())},
                  {"metric": "msi_schools", "value": int(campus.msi.sum())}, {"metric": "pu_c", "value": round(c, 3)},
                  {"metric": "recovery_median_v2", "value": round(rc2["median"], 3)},
                  {"metric": "recovery_p10_v2", "value": round(rc2["p10"], 3)},
                  {"metric": "recovery_p90_v2", "value": round(rc2["p90"], 3)},
                  {"metric": "recovery_median_fit_x_size", "value": round(rc2["median_opportunity"], 3)},
                  {"metric": "recovery_median_raw_cs_share", "value": round(rc1["median"], 3)},
                  {"metric": "recovery_median_baseline_cs_size", "value": round(bl["median"], 3)},
                  {"metric": "loo_small_partners_fit_minus_size_pts", "value": round(float(small.fit_minus_size.mean()), 1)},
                  {"metric": "stable_in_top100", "value": int(top.head(100).stable.sum())}]).to_csv(out / f"{tag}campus_metrics.csv", index=False)

    show = ["name", "state", "cs_students_eb", "fit_score", "fit_low", "fit_high", "opportunity"]
    print("\nMission list (MSI or 40%+ Pell):")
    print(mission[show].head(12).to_string(index=False, float_format=lambda x: f"{x:.0f}"))
    print("\nTop metro clusters:\n", clusters[["cluster", "schools", "cs_students", "msi_schools"]].head(8).to_string(index=False))
    print(f"\nStable in top 100 across {N_BOOT} bootstrap refits: {int(top.head(100).stable.sum())} of 100")


if __name__ == "__main__":
    main()
