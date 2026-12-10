"""Writes the JSON files behind the project dashboard from the CSVs in data/.
Run after ./run_all.sh:  python3 export_dashboard.py  (reads tests/results.xml if present)"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

D, OUT = Path("data"), Path("dashboard_data")
OUT.mkdir(exist_ok=True)


def dump(name, df):
    rows = json.loads(df.to_json(orient="records"))
    (OUT / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) if name == "map" else json.dumps(rows, ensure_ascii=False, indent=0))
    print(f"{name}.json: {len(rows)} rows")


cols = ["unitid", "name", "city", "state", "cs_students_eb", "pell_share", "msi", "fit_score", "fit_low", "fit_high",
        "top100_share", "stable", "opportunity", "why"]
top = pd.read_csv(D / "top_targets.csv").head(20).assign(list="all")
mis = pd.read_csv(D / "top_targets_mission.csv").head(20).assign(list="mission")
dump("targets", pd.concat([mis, top])[cols + ["list"]].rename(columns={"cs_students_eb": "cs_students"})
     .assign(opportunity=lambda d: d.opportunity.round(1)))

allp = pd.read_csv(D / "all_scored.csv")
dump("partners", allp[allp.partner == 1][["unitid", "name", "state", "fit_score"]])
dump("schools", pd.DataFrame([{"group": "partner", "schools": int(allp.partner.sum())},
                              {"group": "not partner", "schools": int((allp.partner == 0).sum())}]))
m = pd.read_csv(D / "campus_metrics.csv").set_index("metric")["value"]
dump("campus_metrics", pd.DataFrame([{"metric": k, "value": float(v)} for k, v in m.items()]))
dump("recovery", pd.DataFrame([
    {"method": "Random order", "median_percentile": 0.5},
    {"method": "Fit model", "median_percentile": m["recovery_median_v2"]},
    {"method": "Biggest CS program first", "median_percentile": m["recovery_median_baseline_cs_size"]},
    {"method": "Fit × size (target list)", "median_percentile": m["recovery_median_fit_x_size"]}]))
dump("loo", pd.read_csv(D / "partner_recovery_by_school.csv"))
dump("clusters", pd.read_csv(D / "metro_clusters.csv").head(10).drop(columns=["lat", "lon"]))
dump("states", pd.read_csv(D / "state_clusters.csv").head(12))
hs = pd.read_csv(D / "hubspot_import.csv")
dump("hubspot", pd.DataFrame([{"schools": len(hs), "with_domain": int(hs["Company Domain Name"].notna().sum()),
                               "mission": int((hs["Mission list"] == "Yes").sum())}]))

doubts = pd.read_csv(D / "doubts.csv")
clips = pd.read_csv(D / "clip_candidates.csv")
best = clips[clips["rank"] == 1].set_index("doubt_id")
rev = pd.read_csv(D / "clip_review.csv").set_index("doubt_id") if (D / "clip_review.csv").exists() else None
dump("doubts", doubts.assign(video=doubts.id.map(best.video), start=doubts.id.map(best.start),
                             link=doubts.id.map(best.link), status=doubts.id.map(best.status),
                             review=doubts.id.map(rev.verdict) if rev is not None else None,
                             review_note=doubts.id.map(rev.note) if rev is not None else None))

P3, P4 = D / "phase3", D / "phase4"
dump("p3_funnel", pd.read_csv(P3 / "demo_funnel.csv").fillna(1.0))
r = pd.read_csv(P3 / "demo_reminders_today.csv")
dump("p3_reminders", r.groupby("rule_id").size().rename("reminders").reset_index().sort_values("reminders", ascending=False))
kit = pd.read_csv(P3 / "demo_test_kit_check.csv").iloc[0]
plan = pd.read_csv(P3 / "demo_test_plan.csv").iloc[0]
dump("p3_kit", pd.DataFrame([{"false_alarm_rate": kit.false_alarm_rate, "power": kit.power_at_planned_n,
                              "per_group": int(plan.per_group), "base_rate": plan.base_rate, "min_lift_pts": plan.min_lift_pts}]))
dump("p3_readout", pd.read_csv(P3 / "demo_test_readout.csv", dtype={"p_value": str}))
dump("p4_attr", pd.read_csv(P4 / "demo_attribution.csv"))
dump("p4_check", pd.read_csv(P4 / "demo_method_check.csv"))
dump("p4_holdout", pd.read_csv(P4 / "demo_holdout_readout.csv", dtype={"p_value_text": str}))

x = Path("tests/results.xml")
if x.exists():
    rows = {}
    for tc in ET.parse(x).iter("testcase"):
        area = tc.get("classname").split(".")[-1].replace("test_", "")
        ok = not any(c.tag in ("failure", "error") for c in tc)
        skip = any(c.tag == "skipped" for c in tc)
        a = rows.setdefault(area, {"area": area, "tests": 0, "passed": 0, "skipped": 0})
        a["tests"] += 1; a["passed"] += ok and not skip; a["skipped"] += skip
    names = {"campus": "Campus engine", "clips": "Clip finder", "phase3": "Phase 3 reminders and tests",
             "phase4": "Phase 4 attribution", "validate": "Input checks", "cli": "Command line", "skills": "Skills radar",
             "portfolio": "Portfolio optimizer", "job_market": "Job-market layer", "site_check": "Website checker",
             "ai_visibility": "AI-visibility tracker", "earnings_gap": "Earnings gap", "funders": "Funder prospects",
             "sponsors": "Employer sponsors"}
    dump("tests", pd.DataFrame([dict(v, area=names.get(k, k)) for k, v in rows.items()]))

if (D / "new_partner_blind_test.csv").exists():
    dump("blind", pd.read_csv(D / "new_partner_blind_test.csv").drop(columns=["why"]))
P4 = D / "phase4"
if (P4 / "holdout_plan.csv").exists():
    hp = pd.read_csv(P4 / "holdout_plan.csv")
    dump("holdout_plan", hp.groupby(["stratum", "arm"]).size().unstack(fill_value=0).reset_index())
    pw = pd.read_csv(P4 / "holdout_power.csv")
    dump("holdout_power", pw[pw.true_lift == 1.0].drop(columns="true_lift"))

# ---------------------------------------------------------------- extended modules
def opt(name, path, f=lambda d: d):
    if Path(path).exists():
        dump(name, f(pd.read_csv(path)))


C = D / "choice"
opt("choice_tradeoffs", C / "trade_offs.csv")
opt("choice_importance", C / "importance.csv")
opt("choice_scenarios", C / "scenarios.csv")
opt("choice_recovery", C / "recovery_check.csv")
if (C / "simulator_students.json").exists():
    sim = json.loads((C / "simulator_students.json").read_text())
    dump("choice_students", pd.DataFrame([{"cc": int(s["cc"]), "fg": int(s["fg"]), **{f"b{i}": v for i, v in enumerate(s["b"])}}
                                          for s in sim["students"]]))
opt("uplift_policies", P3 / "demo_uplift_policies.csv")
opt("uplift_qini", P3 / "demo_uplift_qini.csv")
opt("uplift_segments", P3 / "demo_uplift_segments.csv")
opt("mmm_contrib", P4 / "demo_mmm_contributions.csv")
opt("mmm_geo", P4 / "demo_mmm_geo.csv")
opt("mmm_geo_gap", P4 / "demo_mmm_geo_gap.csv")
opt("mmm_plan", P4 / "demo_mmm_plan.csv")
opt("mmm_plan_summary", P4 / "demo_mmm_plan_summary.csv")
opt("mmm_check", P4 / "demo_mmm_check.csv")
W = D / "website"
opt("web_policies", W / "demo_policy_comparison.csv")
opt("web_learned", W / "demo_learned_messages.csv")
opt("web_daily", W / "demo_daily_rates.csv")
E = D / "early_warning"
opt("ew_check", E / "demo_model_check.csv")
opt("ew_hazard", E / "demo_hazard_by_week.csv")
opt("ew_support", E / "demo_support_test.csv")
opt("ew_risk", E / "demo_risk_list_week3.csv", lambda d: d.head(8))
I = D / "impact"
opt("impact_effects", I / "demo_effects.csv")
opt("impact_design", I / "demo_design_comparison.csv")
opt("impact_balance", I / "demo_balance.csv")
F = D / "forecast"
opt("fc_forecast", F / "demo_forecast.csv", lambda d: d[d.level.str.match("Total|Course: ")])
opt("fc_staffing", F / "demo_staffing.csv", lambda d: d[d.case == "likely"])
opt("fc_backtest", F / "demo_backtest.csv")
opt("fc_history", F / "demo_history_total.csv")
CL = D / "clips"
opt("clip_bandit", CL / "demo_bandit_vs_equal.csv")
opt("clip_doubts", CL / "demo_doubt_conversion.csv")
opt("skill_trends", D / "demo_skill_trends.csv", lambda d: d[d.changes > 0])

if x.exists():   # finer test areas for the extended modules
    area_of = [("choice", "Choice simulator"), ("uplift", "Uplift reminders"), ("geo", "Mix model + geo tests"),
               ("calibration", "Mix model + geo tests"), ("planner", "Mix model + geo tests"), ("adstock", "Mix model + geo tests"),
               ("weekly", "Mix model + geo tests"), ("bandit", "Website engine"), ("server", "Website engine"),
               ("website", "Website engine"), ("early", "Early warning"), ("risk", "Early warning"), ("course", "Early warning"),
               ("matching", "Impact evaluation"), ("methods", "Impact evaluation"), ("forecast", "Demand forecast"),
               ("staffing", "Demand forecast"), ("vtt", "Clip cutting + learning"), ("crop", "Clip cutting + learning"),
               ("cut", "Clip cutting + learning"), ("clip", "Clip cutting + learning"), ("change", "Skills trends"),
               ("segment", "Skills trends"), ("extended_cli", "Command line")]
    rows = {}
    for tc in ET.parse(x).iter("testcase"):
        mod = tc.get("classname").split(".")[-1].replace("test_", "")
        if mod == "extensions":
            n = tc.get("name").replace("test_", "")
            area = next((a for k, a in area_of if n.startswith(k)), "Extended modules")
        else:
            area = names.get(mod, mod)
        ok = not any(c.tag in ("failure", "error") for c in tc)
        skip = any(c.tag == "skipped" for c in tc)
        a = rows.setdefault(area, {"area": area, "tests": 0, "passed": 0, "skipped": 0})
        a["tests"] += 1; a["passed"] += ok and not skip; a["skipped"] += skip
    dump("tests", pd.DataFrame(list(rows.values())))

# ---------------------------------------------------------------- map of every scored college (for the website hero)
if (D / "all_scored.csv").exists():
    a = pd.read_csv(D / "all_scored.csv").dropna(subset=["lat", "lon"])
    top = set(pd.read_csv(D / "top_targets.csv").unitid) if (D / "top_targets.csv").exists() else set()
    a = a.assign(rank=a.where(a.partner != 1).opportunity.rank(ascending=False, method="min"))
    m = pd.DataFrame({"n": a.name, "c": a.city, "s": a.state, "la": a.lat.round(3), "lo": a.lon.round(3),
                      "o": a.opportunity.fillna(0).round(0), "f": a.fit_score.round(0),
                      "fl": a.fit_low.round(0), "fh": a.fit_high.round(0), "st": a.stable.fillna(0).astype(int),
                      "cs": a.cs_students.round(0), "pe": a.pell_share.round(2), "m": a.msi.fillna(0).astype(int),
                      "y2": a.two_year.astype(int), "pu": a.public.astype(int), "w": a.why.fillna(""),
                      "r": a["rank"].fillna(0).astype(int), "p": a.partner.fillna(0).astype(int),
                      "t": a.unitid.isin(top).astype(int)})
    # exact per-trait explanation of each fit score (log-odds terms x 100), in FEATURES order
    if (D / "fit_explanations.csv").exists():
        e = pd.read_csv(D / "fit_explanations.csv").set_index("unitid")
        m["e"] = [[int(round(v * 100)) for v in e.loc[u]] if u in e.index else [] for u in a.unitid]
    # local tech job market (written by job_market.py in the weekly GitHub Actions run)
    if (D / "job_market.csv").exists():
        j = pd.read_csv(D / "job_market.csv", dtype={"cbsa": str}).set_index("unitid")
        m["jm"] = [j.metro.get(u) if isinstance(j.metro.get(u), str) else "" for u in a.unitid]
        m["tj"] = [int(j.tech_jobs.get(u)) if pd.notna(j.tech_jobs.get(u)) else 0 for u in a.unitid]
        m["ji"] = [float(j.job_index.get(u, 0)) for u in a.unitid]
        m["jw"] = [int(j.sw_dev_median_wage.get(u)) if pd.notna(j.sw_dev_median_wage.get(u)) else 0 for u in a.unitid]
        occ = int(j["occupations"].max()) if "occupations" in j and j["occupations"].notna().any() else 1
        dump("job_meta", pd.DataFrame([{"label": "software developer jobs" if occ <= 1 else "tech jobs",
                                        "occupations": occ, "metros": int(j.cbsa.nunique()), "matched": int(j.tech_jobs.notna().sum())}]))
    # CS graduate earnings gap (written by earnings_gap.py in the monthly GitHub Actions run)
    if (D / "earnings_gap.csv").exists():
        g = pd.read_csv(D / "earnings_gap.csv").set_index("unitid")
        m["ce"] = [int(g.cs_earn.get(u)) if pd.notna(g.cs_earn.get(u)) else 0 for u in a.unitid]
        m["cg"] = [int(g.gap_vs_state.get(u)) if pd.notna(g.gap_vs_state.get(u)) else 0 for u in a.unitid]
        m["gi"] = [float(g.gap_index.get(u, 0.5)) for u in a.unitid]
        m["sm"] = [int(g.state_median.get(u)) if pd.notna(g.state_median.get(u)) else 0 for u in a.unitid]
    dump("map", m)

# ---------------------------------------------------------------- portfolio optimizer
P = D / "portfolio"
if (P / "scenarios.csv").exists():
    dump("portfolio", pd.read_csv(P / "scenarios.csv"))
    dump("portfolio_frontier", pd.read_csv(P / "frontier.csv"))
    dump("portfolio_sensitivity", pd.read_csv(P / "sensitivity.csv"))

# ---------------------------------------------------------------- weekly monitors (GitHub Actions)
MO = D / "monitors"
if (MO / "site_check.json").exists():
    sc = json.loads((MO / "site_check.json").read_text())
    dump("site_check", pd.DataFrame(sc["issues"]).assign(checked=sc["checked"]) if sc["issues"] else pd.DataFrame([{"checked": sc["checked"], "check": "none"}]))
opt("site_check_history", MO / "site_check_history.csv")
opt("ai_visibility", MO / "ai_visibility_summary.csv")
if (D / "skills_history").exists():
    files = sorted((D / "skills_history").glob("*.csv"))
    if files:
        h = pd.concat([pd.read_csv(f) for f in files])
        h["share"] = (h.postings_with_skill / h.total_postings).round(3)
        dump("skills_weekly", h[["date", "skill", "share", "total_postings"]])
opt("skill_trends_real", D / "skill_trends.csv")

# ---------------------------------------------------------------- skills radar (refreshed weekly by the monitors workflow)
def keep_meta(name, rows, input_text):
    """Rewrite a {rows, meta} file with new rows, keeping its code panel and updating its input line."""
    f = OUT / f"{name}.json"
    meta = json.loads(f.read_text()).get("meta", []) if f.exists() else []
    meta = [{**m, "value": Path(m["label"]).read_text()} if Path(m.get("label", "")).suffix == ".py" and Path(m["label"]).exists() else m
            for m in meta if m.get("label") != "Input"] + [{"label": "Input", "value": input_text}]   # code panel = current file
    f.write_text(json.dumps({"rows": json.loads(rows.to_json(orient="records")), "meta": meta}, ensure_ascii=False, indent=0))
    print(f"{name}.json: {len(rows)} rows")


if (D / "skills_postings.csv").exists():
    sp = pd.read_csv(D / "skills_postings.csv")
    snaps = sorted((D / "skills_history").glob("*.csv")) if (D / "skills_history").exists() else []
    when = pd.Timestamp(snaps[-1].stem) if snaps else pd.Timestamp(pd.to_datetime(sp.updated, utc=True, errors="coerce").max().date())
    day = f"{when:%b} {when.day}, {when.year}"
    src = f"Public Greenhouse and Lever job-board feeds, pulled {day}; early-career titles only"
    keep_meta("postings", pd.DataFrame([{"postings": len(sp), "companies": int(sp.company.nunique()), "date": day}]), src)
    ov = pd.read_csv(D / "skills_overall.csv")
    keep_meta("skills", ov[ov.skills != "Communication & teamwork"].assign(share=lambda d: d.share.round(3)), src)
    keep_meta("roles", pd.read_csv(D / "skills_roles.csv"), src)
    keep_meta("coverage", pd.read_csv(D / "skills_coverage.csv")[["pathway", "role", "coverage", "covered_skills"]], src)

# ---------------------------------------------------------------- funders, sponsors (GitHub Actions, monthly)
F = D / "funders"
KEEP_UPPER = {"TD", "NBA", "PNC", "IBM", "UPS", "AT&T", "USA", "US", "GS", "BNY", "II", "III", "IV", "NY", "CA", "TX", "FL",
              "NJ", "DC", "LLC", "KPMG", "EY", "AARP", "CIT", "SAP", "HP", "AMD", "NFL", "MLB", "NHL", "CME", "ATT", "RBC"}
NAME_FIX = {"JPMORGAN": "JPMorgan", "PWC": "PwC", "FDN": "Foundation", "NATL": "National", "MCKINSEY": "McKinsey",
            "MCDONALDS": "McDonald's", "IMPACTASSETSINC": "ImpactAssets Inc", "PAYPAL": "PayPal", "EBAY": "eBay",
            "KLA": "KLA", "JOBSFIRSTNYC": "JobsFirstNYC", "GITLAB": "GitLab", "DBA": "dba", "LINKEDIN": "LinkedIn",
            "YOUTUBE": "YouTube", "SALESFORCE": "Salesforce", "MACKENZIE": "MacKenzie", "MCARTHUR": "MacArthur", "BLACKROCK": "BlackRock"}
SMALL = {"and", "of", "the", "for", "in", "on", "at", "to"}


def org_name(n):
    """IRS e-files often store names in capitals ('THE BANK OF AMERICA CHARITABLE'): show them in title case."""
    n = str(n).strip()
    if sum(c.isupper() for c in n) < 0.6 * max(1, sum(c.isalpha() for c in n)):
        return n                                   # already mixed case
    out = []
    for i, w in enumerate(n.split()):
        core = w.strip(",.")
        if core in NAME_FIX:
            out.append(w.replace(core, NAME_FIX[core]))
        elif core in KEEP_UPPER or (len(core) <= 3 and not any(c in "AEIOUY" for c in core) and core.isalpha()):
            out.append(w)
        elif i and core.lower() in SMALL:
            out.append(w.lower())
        else:
            t = "-".join(p[:1].upper() + p[1:].lower() for p in w.split("-"))
            out.append(t[:2] + t[2:3].upper() + t[3:] if t.startswith("Mc") and len(t) > 3 else t)   # McGovern
    return " ".join(out)


if (F / "prospects.csv").exists():
    dump("funder_prospects", pd.read_csv(F / "prospects.csv").head(60).assign(funder=lambda d: d.funder.map(org_name)))
    opt("funder_current", F / "codepath_funders.csv", lambda d: d.assign(funder=d.funder.map(org_name)))
    g = pd.read_csv(F / "grants.csv")
    dump("funder_meta", pd.DataFrame([{"method": (F / "method.txt").read_text() if (F / "method.txt").exists() else "",
                                       "grants": len(g), "funders": int(g.funder_ein.nunique()),
                                       "years": ", ".join(sorted(set(map(str, g.tax_year)))),
                                       "by_grantee": "; ".join(f"{k}: {v}" for k, v in g.groupby("grantee").funder_ein.nunique().sort_values(ascending=False).items())}]))
S = D / "sponsors"
if (S / "hub_summary.csv").exists():
    dump("hub_summary", pd.read_csv(S / "hub_summary.csv"))
    dump("hub_employers", pd.read_csv(S / "hub_employers.csv"))
    opt("remote_employers", S / "remote_employers.csv")
