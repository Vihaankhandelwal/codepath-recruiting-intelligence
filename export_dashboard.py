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
    (OUT / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0))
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
             "phase4": "Phase 4 attribution", "validate": "Input checks", "cli": "Command line", "skills": "Skills radar"}
    dump("tests", pd.DataFrame([dict(v, area=names.get(k, k)) for k, v in rows.items()]))

if (D / "new_partner_blind_test.csv").exists():
    dump("blind", pd.read_csv(D / "new_partner_blind_test.csv").drop(columns=["why"]))
P4 = D / "phase4"
if (P4 / "holdout_plan.csv").exists():
    hp = pd.read_csv(P4 / "holdout_plan.csv")
    dump("holdout_plan", hp.groupby(["stratum", "arm"]).size().unstack(fill_value=0).reset_index())
    pw = pd.read_csv(P4 / "holdout_power.csv")
    dump("holdout_power", pw[pw.true_lift == 1.0].drop(columns="true_lift"))
