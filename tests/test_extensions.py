"""Tests for the extended modules. Each module that needs CodePath data is checked against
simulated data where the right answer is known."""
import json
import shutil
import subprocess
import sys
import threading
import urllib.request

import numpy as np
import pandas as pd
import pytest

import validate


def run(root, *args):
    return subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True, timeout=900)


# ================================================================ Student Choice Simulator
@pytest.fixture(scope="module")
def choice():
    import choice_study as cs
    d = cs.design(versions=4, tasks=12, seed=7, sweeps=2)
    resp, seg, B, hold = cs.simulate_respondents(d, n=300, seed=11)
    fit = cs.fit_hb(resp, d, iters=2000, burn=1000)
    return cs, d, resp, seg, B, hold, fit


def test_choice_design_is_balanced_and_has_no_identical_pairs(choice):
    cs, d = choice[0], choice[1]
    for a, levels in cs.ATTRS.items():
        counts = d[a].value_counts()
        assert set(counts.index) == set(levels)
        assert counts.max() - counts.min() <= len(d) * 0.25
    for (_, _), g in d.groupby(["version", "task"]):
        a, b = g.sort_values("alt")[list(cs.ATTRS)].to_numpy()
        assert (a != b).sum() >= 2
    assert np.isfinite(d.attrs["d_error"])
    md = cs.survey_md(d)
    assert md.count("## Version") == 4 and "I wouldn't apply to either" in md


def test_choice_hb_recovers_known_preferences(choice):
    cs, d, resp, seg, B, hold, fit = choice
    rc = cs.recovery_check(fit, B, hold, cs.fit_aggregate_mnl(resp, d)).set_index("check").value
    assert rc["corr(estimated, true) population means"] > 0.95
    assert rc["holdout hit rate, HB (per-student)"] > 0.5
    assert rc["holdout hit rate, HB (per-student)"] >= rc["holdout hit rate, plain logit (everyone the same)"] - 0.02
    assert 0.15 < rc["Metropolis acceptance rate"] < 0.5


def test_choice_simulator_direction_and_groups(choice):
    cs, d, resp, seg, B, hold, fit = choice
    prof = {k: {**cs.BASELINE, **v} for k, v in cs.SCENARIOS.items()}
    sim = cs.simulate(fit, prof, seg)
    allg = sim[sim.group == "All students"].set_index("scenario")
    assert allg.loc["Cut to 5 hours a week", "change_pts"] > 0          # fewer hours always helps
    assert allg.loc["Add college credit", "change_pts"] > 0
    assert (sim.low90 <= sim.apply_share).all() and (sim.apply_share <= sim.high90).all()
    cc = sim[(sim.scenario == "Add college credit") & (sim.group.isin(["Community college", "Four-year"]))].set_index("group")
    assert cc.loc["Community college", "change_pts"] > cc.loc["Four-year", "change_pts"]   # built into the truth
    to = cs.trade_offs(fit).set_index("feature")
    assert to.loc["Guaranteed first-round interview", "worth_hours_per_week"] > 0


def test_choice_responses_validation(choice):
    d = choice[1]
    bad = pd.DataFrame({"respondent_id": ["r1", "r1"], "version": [1, 1], "task": [1, 99], "choice": [1, 5]})
    with pytest.raises(validate.InputError, match="choice must be"):
        validate.choice_responses(bad, d)
    bad2 = pd.DataFrame({"respondent_id": ["r1"], "version": [1], "task": [99], "choice": [1]})
    with pytest.raises(validate.InputError, match="not in the design"):
        validate.choice_responses(bad2, d)


# ================================================================ Uplift reminders
@pytest.fixture(scope="module")
def uplift():
    import uplift_nudges as un
    df, truth = un.demo_pilot(n=20000, seed=0)
    return un, df, truth, un.run(df, truth)


def test_uplift_models_find_who_reminders_help(uplift):
    un, df, truth, res = uplift
    er = res["effect_recovery"].set_index(["arm", "model"]).corr_with_true_effect
    assert er[("targeted", "X-learner")] > 0.6
    q = res["qini"].set_index(["arm", "model"])
    for m in ("T-learner", "X-learner"):
        assert q.loc[("targeted", m), "extra_finishers_top30_per_1000"] > 2 * q.loc[("targeted", m), "extra_finishers_random30_per_1000"]


def test_uplift_policy_beats_blanket_reminders_per_email(uplift):
    res = uplift[3]["policies"].set_index("policy")
    every = res.loc["Targeted reminder to everyone"]
    for p in ("Uplift policy (X-learner)", "Uplift policy (logistic with interactions)"):
        assert res.loc[p, "reminders_sent_per_1000"] < every.reminders_sent_per_1000
        assert res.loc[p, "finish_rate_true"] >= every.finish_rate_true - 0.003
        assert res.loc[p, "extra_finishers_per_1000_reminders"] > every.extra_finishers_per_1000_reminders
    assert res.recommended.sum() == 1


def test_uplift_off_policy_estimate_covers_truth(uplift):
    res = uplift[3]["policies"]
    covered = ((res.ci95_low <= res.finish_rate_true) & (res.finish_rate_true <= res.ci95_high)).mean()
    assert covered >= 0.85


def test_uplift_pilot_validation():
    df = pd.DataFrame({"applicant_id": [f"a{i}" for i in range(90)], "arm": ["none", "general", "maybe"] * 30,
                       "finished": [0, 1] * 45, "days_stuck": range(90)})
    with pytest.raises(validate.InputError, match="arm must be"):
        validate.uplift_pilot(df)


# ================================================================ Mix model + geo experiment
@pytest.fixture(scope="module")
def mmm():
    import mix_model as mm
    df, truth = mm.demo_panel()
    df, exp = mm.add_geo_test(df, truth)
    truth["contrib"]["info_sessions"] += exp["true_incremental"]; truth["total"] += exp["true_incremental"]
    return mm, df, truth, exp, mm.run(df, exp, truth, reps=6)


def test_adstock_and_hill_by_hand():
    import mix_model as mm
    assert np.allclose(mm.adstock(np.array([1.0, 0, 0]), 0.5), [1, 0.5, 0.25])
    assert mm.hill(2.0, 2.0) == 0.5


def test_geo_experiment_measures_true_lift(mmm):
    g = mmm[4]["geo"].iloc[0]
    assert g.ci90_low <= g.true_lift <= g.ci90_high
    assert g.p_value < 0.05
    assert abs(g.uncalibrated_model_lift - g.true_lift) > abs(g.calibrated_model_lift - g.true_lift)


def test_calibration_reduces_channel_error(mmm):
    c = mmm[4]["check"].iloc[0]
    assert c.mean_abs_error_pts_calibrated < c.mean_abs_error_pts_uncalibrated
    assert c.mape_model < c.mape_naive_last_weeks


def test_planner_respects_budget_and_data_range(mmm):
    p = mmm[4]["plan"]
    assert abs(p.recommended_spend.sum() - p.current_spend.sum()) < 1e-3 * p.current_spend.sum()
    assert (p.recommended_units_per_week <= 3 * p.current_units_per_week + 1e-6).all()
    assert mmm[4]["plan_summary"].gain_pct.iloc[0] >= -1e-6


def test_weekly_outreach_validation(root):
    df = pd.read_csv(root / "templates/weekly_outreach_template.csv")
    validate.weekly_outreach(df.astype(str), ["info_sessions", "tech_fellow_hours", "social_spend", "creator_posts", "email_sends_k"])
    with pytest.raises(validate.InputError, match="missing region-week"):
        validate.weekly_outreach(df.iloc[1:].astype(str), ["info_sessions", "tech_fellow_hours", "social_spend",
                                                           "creator_posts", "email_sends_k"])


# ================================================================ Website engine
@pytest.fixture(scope="module")
def web():
    import website_bandit as wb
    logs, model = wb.simulate(days=30, per_day=800, seed=1)
    return wb, logs, model


def test_bandit_beats_static_page(web):
    wb, logs, model = web
    s = wb.summarize(logs).set_index("policy")
    assert s.loc["Adaptive engine (bandit)", "expected_starts"] > s.loc["Static page (one message)", "expected_starts"]
    assert s.loc["Adaptive engine (bandit)", "regret_vs_best_possible"] < s.loc["A/B test, then winner", "regret_vs_best_possible"]


def test_bandit_logs_valid_propensities_and_offline_eval(web):
    wb, logs, model = web
    L = logs["bandit"]
    assert ((L.propensity > 0) & (L.propensity <= 1)).all()
    assert L.holdout.mean() == pytest.approx(0.10, abs=0.02)
    rng = np.random.default_rng(0)
    p = model.action_probs(wb.features("tiktok", "mobile", "open"), rng)
    assert p.sum() == pytest.approx(1) and (p >= 0.10 / len(wb.ARMS) - 1e-9).all()
    R = wb.true_rates().set_index(["source", "device", "phase", "arm"]).rate
    pol = lambda r: "waitlist" if r.phase == "closed" else "interview_prep"
    est = wb.ips_value(L, pol)
    true = np.mean([R[(r.source, r.device, r.phase, pol(r))] for r in L.itertuples()])
    assert abs(est - true) / true < 0.35


def test_bandit_server_end_to_end(tmp_path, web):
    wb = web[0]
    import bandit_server as bs
    (tmp_path / "model.json").write_text(json.dumps(web[2].to_json()))
    srv, eng = bs.serve(tmp_path / "model.json", tmp_path / "events.csv", port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        v = json.load(urllib.request.urlopen(base + "/variant?source=tiktok&device=mobile&phase=open"))
        assert v["arm"] in wb.ARMS and 0 < v["propensity"] <= 1 and v["log_id"]
        bad = json.load(urllib.request.urlopen(base + "/variant?source=<script>&device=x&phase=y"))
        assert bad["default"] and bad["arm"] == wb.DEFAULT_ARM
        req = urllib.request.Request(base + "/event", data=json.dumps({"log_id": v["log_id"], "applied": 1}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        assert json.load(urllib.request.urlopen(req))["ok"]
        assert json.load(urllib.request.urlopen(base + "/health"))["model_loaded"]
    finally:
        srv.shutdown()
    log = pd.read_csv(tmp_path / "events.csv")
    assert len(log) == 1 and log.applied.iloc[0] == 1
    validate.website_logs(log.astype(str), wb.ARMS, wb.SOURCES, wb.DEVICES, wb.PHASES)


def test_server_without_model_serves_default(tmp_path):
    import bandit_server as bs, website_bandit as wb
    eng = bs.Engine(tmp_path / "missing.json", tmp_path / "e.csv")
    assert eng.variant("tiktok", "mobile", "open")["arm"] == wb.DEFAULT_ARM


# ================================================================ Early warning
@pytest.fixture(scope="module")
def ew(tmp_path_factory):
    import early_warning as e
    return e, e.run_demo(tmp_path_factory.mktemp("ew"))


def test_early_warning_ranks_dropouts(ew):
    c = ew[1]["model_check"].iloc[0]
    assert c.auc_next_week_dropout > 0.75
    assert c.dropout_rate_flagged > 3 * c.dropout_rate_everyone
    assert c.calibration_max_gap_pts < 5


def test_early_warning_finds_week3_stall_and_ta_effect(ew):
    hz = ew[1]["hazard_by_week"].set_index("week").dropout_rate_next_week
    assert hz.idxmax() == 3
    sup = ew[1]["support_test"].set_index("support")
    assert sup.loc["ta_checkin", "vs_nothing_pts"] > 0 and sup.loc["ta_checkin", "ci95_low_pts"] > 0


def test_risk_list_has_reasons(ew):
    rl = ew[1]["risk_list_week3"]
    assert rl.risk_next_week.is_monotonic_decreasing
    assert rl.why.str.len().min() > 5


def test_course_activity_validation():
    df = pd.DataFrame({"student_id": ["s1"] * 3, "week": [1, 2, 3], "missed_assignment": [0, 1, 1],
                       "missed_session": [0, 0, 1], "office_hours": [0, 0, 0], "dropped_next": [0, 1, 0]})
    with pytest.raises(validate.InputError, match="after the week they stopped"):
        validate.course_activity(df.astype(str))
    ok = validate.course_activity(df.assign(dropped_next=[0, 0, 1]).astype(str))
    assert ok.missed_streak.tolist() == [0, 0, 1]


# ================================================================ Impact evaluation
@pytest.fixture(scope="module")
def impact():
    import impact_eval as ie
    return ie, ie.run(ie.demo_outcomes(comparison="waitlisted"), reps=80, truth=ie.TRUE_EFFECT)


def test_matching_balances_and_recovers_effect(impact):
    ie, res = impact
    s = res["summary"].iloc[0]
    assert s.max_abs_smd_after < 0.1 < s.max_abs_smd_before
    i = res["effects"].iloc[0]
    assert i.ci95_low <= i.true_effect <= i.ci95_high
    assert abs(i.matched_effect - i.true_effect) < abs(i.naive_difference - i.true_effect)
    assert i.e_value > 1


def test_methods_note_reports_numbers(impact):
    ie, res = impact
    note = ie.methods_note(res, demo=True)
    assert "DEMO DATA" in note and f"{res['effects'].iloc[0].matched_effect:.1f}" in note


# ================================================================ Demand forecast
@pytest.fixture(scope="module")
def fc(tmp_path_factory):
    import demand_forecast as d
    hist, plan = d.demo_history()
    return d, d.run(hist, plan, tmp_path_factory.mktemp("fc"))


def test_forecast_adds_up_and_ranges_are_ordered(fc):
    d, res = fc
    f = res["forecast"]
    for term, g in f.groupby("term"):
        tot = g[g.level == "Total"].likely.iloc[0]
        assert g[g.level.str.startswith("Course: ")].likely.sum() == pytest.approx(tot, rel=1e-3)
        assert g[g.level.str.startswith("Region: ")].likely.sum() == pytest.approx(tot, rel=1e-3)
    assert ((f.low80 <= f.likely + 1e-6) & (f.likely <= f.high80 + 1e-6)).all()


def test_forecast_beats_same_term_last_year(fc):
    bt = fc[1]["backtest"].set_index("level")
    for lvl in ("Course x region", "Course"):
        assert bt.loc[lvl, "mape_model"] < bt.loc[lvl, "mape_same_term_last_year"]


def test_staffing_math(fc):
    d, res = fc
    s = res["staffing"]
    assert (s.sections == np.ceil(s.enrollments / d.SECTION_SIZE)).all()
    assert (s.tas == np.ceil(s.enrollments / d.STUDENTS_PER_TA)).all()


# ================================================================ Clips: cutting + learning loop
def test_vtt_cues_drop_repeated_lines_and_retime(root):
    import cut_clips as cc
    cues = cc.vtt_cues(root / "templates/sample_captions.en.vtt")
    texts = [t for _, _, t in cues]
    assert len(texts) == len(set(texts))
    srt = cc.window_srt(cues, 2.0, 6.0)
    assert srt.startswith("1\n00:00:0") and "-->" in srt


def test_crop_follows_motion():
    import cut_clips as cc
    w, expr, xs = cc.crop_expr([0.8, 0.82, 0.2], 1280, 720)
    assert xs[0] == xs[1] and xs[2] < xs[0]          # small move ignored, big move followed
    assert w == 404 and "if(lt(t" in expr


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_cut_produces_vertical_clip(tmp_path):
    import cut_clips as cc
    info = cc.selftest(tmp_path)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert info["crop_x_by_segment"][0] > (1280 - 404) / 2       # speaker is on the right


def test_clip_bandit_learns_best_clip():
    import clip_bandit as cb
    res, clips = cb.simulate(weeks=8, seed=2)
    assert res["bandit"].signups.sum() > res["equal"].signups.sum()
    a = cb.thompson_allocation(cb.posterior(res["bandit"]), 20)
    assert a.promotion_slots_next_week.sum() == 20 and a.prob_best.sum() == pytest.approx(1)
    assert a.iloc[0].clip_id == clips.loc[clips.rate.idxmax(), "clip_id"]


# ================================================================ Skills trends
def test_change_points_found_where_planted():
    import skill_trends as st
    hist, truth = st.demo_history()
    res = st.detect(hist).set_index("skill")
    start = pd.Timestamp("2026-06-01")
    for s, (a, b, c) in truth.items():
        if c is None:
            assert res.loc[s, "changes"] == 0
        else:
            when = (pd.Timestamp(res.loc[s, "last_change_date"]) - start).days // 7
            assert abs(when - c) <= 3 and res.loc[s, "direction"] == ("rising" if b > a else "falling")


def test_segment_constant_series_has_no_change():
    import skill_trends as st
    rng = np.random.default_rng(0)
    n = np.full(30, 250); k = rng.binomial(n, 0.3)
    assert st.segment(k, n) == []


# ================================================================ Command line on the templates
@pytest.mark.parametrize("args", [
    ["choice_study.py", "--responses", "templates/choice_responses_template.csv", "--design", "templates/choice_design_template.csv", "--iters", "300"],
    ["uplift_nudges.py", "--pilot", "templates/uplift_pilot_template.csv"],
    ["mix_model.py", "--weekly", "templates/weekly_outreach_template.csv", "--experiment", "templates/geo_test_template.csv", "--reps", "2"],
    ["early_warning.py", "--activity", "templates/course_activity_template.csv", "--week", "3"],
    ["impact_eval.py", "--outcomes", "templates/outcomes_template.csv", "--reps", "10"],
    ["demand_forecast.py", "--history", "templates/demand_history_template.csv", "--plan", "templates/partner_plan_template.csv"],
    ["clip_bandit.py", "--performance", "templates/clip_performance_template.csv"],
])
def test_extended_cli_on_templates(root, tmp_path, args):
    r = run(root, *args, "--out", str(tmp_path))
    assert r.returncode == 0, r.stderr[-2000:]
    assert any(tmp_path.iterdir())


def test_website_refit_cli(root, tmp_path):
    r = run(root, "website_bandit.py", "--refit", "templates/website_logs_template.csv", "--model", str(tmp_path / "m.json"),
            "--out", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert set(json.loads((tmp_path / "m.json").read_text())["arms"]) == set(__import__("website_bandit").ARMS)


def test_extended_cli_refuses_personal_data(root, tmp_path):
    df = pd.read_csv(root / "templates/outcomes_template.csv").assign(email="a@b.edu")
    df.to_csv(tmp_path / "bad.csv", index=False)
    r = run(root, "impact_eval.py", "--outcomes", str(tmp_path / "bad.csv"), "--out", str(tmp_path / "o"))
    assert r.returncode != 0 and "Nothing was written" in (r.stdout + r.stderr)
    assert not (tmp_path / "o" / "effects.csv").exists()
