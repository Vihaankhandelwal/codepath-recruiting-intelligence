import numpy as np, pandas as pd, pytest
from scipy import stats
import phase3_nudges as p3

TODAY, DEADLINE = pd.Timestamp("2027-01-12"), pd.Timestamp("2027-01-30")


def app(**stages):
    row = {"applicant_id": "a1", "unsubscribed": 0, **{s: pd.NaT for s in p3.STAGES}}
    row.update({k: pd.Timestamp(v) for k, v in stages.items()})
    return pd.DataFrame([row])


def test_assignment_is_stable_and_balanced():
    ids = [f"x{i}" for i in range(4000)]
    g = [p3.assign(i, "t1") for i in ids]
    assert g == [p3.assign(i, "t1") for i in ids]
    assert abs(g.count("variant") / len(g) - 0.5) < 0.03
    assert stats.binomtest(g.count("variant"), len(g)).pvalue > 0.01


def test_assignment_differs_across_tests():
    ids = [f"x{i}" for i in range(2000)]
    same = np.mean([p3.assign(i, "t1") == p3.assign(i, "t2") for i in ids])
    assert 0.45 < same < 0.55                       # independent tests, not the same split reused


@pytest.mark.parametrize("base,lift,expected", [(0.30, 0.05, 1377), (0.55, 0.05, 1534), (0.10, 0.02, 3843)])
def test_sample_size_matches_standard_formula(base, lift, expected):
    assert abs(p3.sample_size(base, lift) - expected) <= 2   # Fleiss two-proportion values


def test_ab_kit_error_rates():
    chk = p3.simulate_check(reps=1000)
    assert chk["false_alarm_rate"] < 0.07 and chk["power_at_planned_n"] > 0.72


def test_readout_ci_covers_the_truth_about_95_percent():
    rng = np.random.default_rng(5); hits = 0; reps = 400
    for _ in range(reps):
        n = 1500; c, v = rng.binomial(n, 0.30), rng.binomial(n, 0.35)
        r = p3.analyze(pd.DataFrame({"group": ["control", "variant"], "sent": [n, n], "converted": [c, v]})).iloc[0]
        hits += r.ci95_low_pts <= 5 <= r.ci95_high_pts
    assert 0.92 < hits / reps < 0.98


def test_readout_calls():
    def call(cv, vv, uc=0, uv=0, needed=None, n=2000):
        return p3.analyze(pd.DataFrame({"group": ["control", "variant"], "sent": [n, n], "converted": [cv, vv],
                                        "unsubscribed": [uc, uv]}), needed=needed).iloc[0].call
    assert call(600, 720) == "ship variant"
    assert call(720, 600) == "keep control"
    assert call(600, 610).startswith("no clear difference")
    assert call(600, 720, uc=10, uv=40) == "stop: unsubscribes up"
    assert call(600, 720, needed=5000).startswith("keep testing")


def test_readout_survives_zero_and_all_conversions():
    for c in (0, 500):
        r = p3.analyze(pd.DataFrame({"group": ["control", "variant"], "sent": [500, 500], "converted": [c, c]})).iloc[0]
        assert r.p_value == "1.0000" and r.lift_pts == 0


def test_reminder_rules():
    assert p3.plan(app(started_at="2027-01-08"), TODAY, DEADLINE).rule_id.tolist() == ["finish_app"]
    assert p3.plan(app(started_at="2027-01-11"), TODAY, DEADLINE).empty                   # too soon
    assert p3.plan(app(started_at="2026-12-20"), TODAY, DEADLINE).rule_id.tolist() == ["finish_app_2"]
    assert p3.plan(app(started_at="2027-01-01", submitted_at="2027-01-09"), TODAY, DEADLINE).rule_id.tolist() == ["do_assessment"]
    assert p3.plan(app(started_at="2027-01-01", submitted_at="2027-01-02", assessment_at="2027-01-03",
                       admitted_at="2027-01-05", enrolled_at="2027-01-06"), TODAY, DEADLINE).empty   # already enrolled
    assert p3.plan(app(started_at="2027-01-11"), TODAY, pd.Timestamp("2027-01-15")).rule_id.tolist() == ["deadline_7"]


def test_unsubscribed_never_get_reminders():
    a = app(started_at="2027-01-01"); a["unsubscribed"] = 1
    assert p3.plan(a, TODAY, DEADLINE).empty


def test_send_caps_gap_and_no_repeats():
    a = app(started_at="2026-12-01")
    recent = pd.DataFrame({"applicant_id": ["a1"], "rule_id": ["finish_app"], "sent_at": ["2027-01-11"]})
    assert p3.plan(a, TODAY, DEADLINE, recent).empty                                       # 2-day gap
    old = pd.DataFrame({"applicant_id": ["a1"] * 2, "rule_id": ["finish_app", "finish_app_2"], "sent_at": ["2026-12-05", "2026-12-15"]})
    assert p3.plan(a, TODAY, DEADLINE, old).empty                                          # both rules already sent
    capped = pd.DataFrame({"applicant_id": ["a1"] * 5, "rule_id": [f"r{i}" for i in range(5)], "sent_at": ["2026-12-01"] * 5})
    assert p3.plan(a, TODAY, DEADLINE, capped).empty                                       # 5 per term


def test_demo_plan_obeys_caps_every_day():
    a = p3.demo_applicants(n=800); sent = pd.DataFrame(columns=["applicant_id", "rule_id", "sent_at"])
    for d in range(14):
        today = TODAY + pd.Timedelta(days=d)
        t = p3.plan(a, today, DEADLINE, sent)
        assert t.applicant_id.is_unique
        sent = pd.concat([sent, t[["applicant_id", "rule_id"]].assign(sent_at=today)], ignore_index=True)
    s = sent.assign(sent_at=pd.to_datetime(sent.sent_at)).sort_values("sent_at")
    assert s.groupby("applicant_id").size().max() <= p3.MAX_PER_TERM
    assert (s.groupby("applicant_id").sent_at.diff().dropna().dt.days >= p3.MIN_GAP_DAYS).all()
    assert not s.duplicated(["applicant_id", "rule_id"]).any()


def test_every_rule_has_an_email_and_variant_only_where_defined(root):
    em = pd.read_csv(root / "templates/reminder_emails.csv")
    rules = {r[0] for r in p3.RULES} | {r[1] for r in p3.DEADLINE_RULES}
    assert rules == set(em.loc[em.variant == "control", "rule_id"])
    assert not em.body.str.contains("@").any()          # no real addresses in templates
    t = pd.DataFrame({"applicant_id": ["a", "b", "c"], "rule_id": ["finish_app", "finish_app", "confirm_spot"],
                      "test_group": ["variant", "control", "variant"]})
    out = p3.attach_email(t)
    assert out.email_variant.tolist() == ["variant", "control", "control"]
    assert out.subject.notna().all()
