import numpy as np, pandas as pd, pytest
import phase4_attribution as p4


def paths(rows):
    return pd.DataFrame({"path": [r[0] for r in rows], "enrolled": [r[1] for r in rows]})


def test_markov_matches_hand_calculation():
    # Paths a>conv, b>conv, a>b>conv, a>null. Chain: start->a 3/4, start->b 1/4; a->conv 1/3, a->b 1/3, a->null 1/3; b->conv 1.
    # P(conv) = 3/4*(1/3 + 1/3) + 1/4 = 0.75.
    # Remove a: only start->b survives => 0.25 => removal effect 2/3.
    # Remove b: start->a->conv only => 3/4*1/3 = 0.25 => removal effect 2/3 (b also loses the a>b hand-off).
    p = paths([(["a"], 1), (["b"], 1), (["a", "b"], 1), (["a"], 0)])
    T, idx = p4.transition_matrix(p)
    assert p4.p_convert(T, idx) == pytest.approx(0.75)
    m = p4.markov_attribution(p).set_index("channel")
    assert m.removal_effect["a"] == pytest.approx(2 / 3, abs=1e-3)
    assert m.removal_effect["b"] == pytest.approx(2 / 3, abs=1e-3)
    assert m.markov_share.sum() == pytest.approx(1)
    assert m.last_touch_enrollments.to_dict() == {"a": 1, "b": 2}


def test_no_enrollments_does_not_crash():
    m = p4.markov_attribution(paths([(["a"], 0), (["b"], 0)]))
    assert (m.removal_effect == 0).all()


def test_touchpoints_become_ordered_paths():
    tp = pd.DataFrame({"applicant_id": ["x", "x", "y"], "timestamp": pd.to_datetime(["2026-10-02", "2026-10-01", "2026-10-01"]),
                       "channel": ["email", "instagram", "email"], "enrolled": [1, 1, 0]})
    p = p4.paths_from_touchpoints(tp).set_index("applicant_id")
    assert p.path["x"] == ["instagram", "email"] and p.enrolled["y"] == 0


def test_exposure_model_recovers_known_effects():
    pth = p4.paths_from_touchpoints(p4.demo_touchpoints(n=4000))
    e = p4.exposure_lift(pth).set_index("channel")["lift_per_exposed_pts"] / 100
    truth = pd.Series(p4.TRUE_LIFT)
    assert (e - truth).abs().max() < 0.03
    assert e.rank().corr(truth.rank(), method="spearman") > 0.8


def test_stratified_holdout_is_balanced():
    s = pd.DataFrame({"unitid": range(90), "size_band": ["small", "mid", "large"] * 30})
    d = p4.design_holdout(s)
    assert (d.groupby("size_band").arm.apply(lambda a: (a == "holdout").sum()) == 15).all()


def test_holdout_ci_coverage_and_false_alarms():
    cover = alarms = 0; reps = 60
    for seed in range(reps):
        h = p4.holdout_lift(p4.demo_holdout(true_lift=1.2, seed=seed), reps=500)
        cover += h["ci90_low"] <= 1.2 <= h["ci90_high"]
        n = p4.holdout_lift(p4.demo_holdout(true_lift=0.0, seed=seed + 1000), reps=500)
        alarms += n["p_value"] < 0.05
    assert cover / reps > 0.8          # nominal 90%
    assert alarms / reps < 0.12        # nominal 5%


def test_p_value_is_never_zero():
    h = p4.holdout_lift(p4.demo_holdout(true_lift=5.0), reps=1000)
    assert 0 < h["p_value"] < 0.01


def test_real_holdout_plan_is_balanced_and_reproducible(root):
    targets = pd.read_csv(root / "data/top_targets.csv")
    a, b = p4.plan_school_holdout(targets, 100), p4.plan_school_holdout(targets, 100)
    assert a.arm.tolist() == b.arm.tolist()
    counts = a.groupby(["stratum", "arm"]).size().unstack(fill_value=0)
    assert (abs(counts.treat - counts.holdout) <= 1).all()
    assert a.unitid.is_unique and len(a) == 100


def test_holdout_power_grows_with_schools():
    pw = p4.holdout_power(n_per_arm=(20, 80), sd=(1.5,), lifts=(1.0,), reps=300)
    assert pw.power.iloc[1] > pw.power.iloc[0]
