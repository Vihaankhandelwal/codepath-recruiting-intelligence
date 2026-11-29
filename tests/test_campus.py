import re
import numpy as np, pandas as pd
import campus_engine as ce


def demo():
    raw, partners = ce.demo_data()
    return ce.mark_partners(ce.build_campus_table(raw), partners)


def test_demo_hidden_partners_rank_well_above_random():
    assert ce.recovery_check(demo(), repeats=5)["median"] > 0.6


def test_empirical_bayes_shrinks_small_schools_more():
    df = pd.DataFrame({"state": ["CA"] * 10, "undergrads": [600] * 5 + [30000] * 5,
                       "cs_share": [0.30, 0.01, 0.05, 0.04, 0.06] * 2})
    df["cs_students"] = df.cs_share * df.undergrads
    out = ce.eb_shrink_cs_share(df)
    assert abs(out.cs_share_eb[0] - 0.30) > abs(out.cs_share_eb[5] - 0.30)
    assert out.cs_share_eb.between(0, 1).all()


def test_runs_without_race_ethnicity_columns():
    raw, partners = ce.demo_data()
    raw = raw.drop(columns=["UGDS_HISP", "UGDS_BLACK"])
    t = ce.build_campus_table(raw)
    assert t["hsi_elig"].sum() == 0 and len(t) > 0


def test_scores_are_deterministic():
    c = demo()
    a, _ = ce.pu_fit_scores(c, boot=5); b, _ = ce.pu_fit_scores(c, boot=5)
    pd.testing.assert_series_equal(a.fit_score, b.fit_score)
    pd.testing.assert_series_equal(a.top100_share, b.top100_share)


def test_score_ranges_are_consistent():
    s, _ = ce.pu_fit_scores(demo(), boot=10)
    assert s.fit_score.between(0, 100).all() and (s.fit_low <= s.fit_high).all()
    assert s[["fit_score", "fit_low", "fit_high", "opportunity"]].notna().all().all()
    assert (s.loc[s.partner == 1, "opportunity"] == 0).all()     # partners never listed as targets


def test_partner_matching_by_name_ignores_punctuation_and_case():
    df = pd.DataFrame({"unitid": [1, 2], "name": ["Johnson C. Smith University", "Other College"]})
    out = ce.mark_partners(df, pd.DataFrame({"name": ["johnson c smith university"], "unitid": [None]}))
    assert out.partner.tolist() == [1, 0]


def test_metro_clusters_need_three_nearby_schools():
    top = pd.DataFrame({"name": list("ABCDE"), "city": ["X"] * 5, "state": ["CA"] * 5, "msi": [1, 0, 1, 0, 0],
                        "lat": [37.33, 37.35, 37.37, 34.05, 40.71], "lon": [-121.88, -121.90, -121.95, -118.24, -74.0],
                        "cs_students_eb": [100] * 5, "opportunity": [5, 4, 3, 2, 1]})
    cl = ce.metro_clusters(top)
    assert len(cl) == 1 and cl.schools[0] == 3 and cl.msi_schools[0] == 2


def test_hubspot_domains_are_clean():
    top = pd.DataFrame({"name": ["A", "B", "C"], "url": ["https://www.sjsu.edu/", "WWW.FIU.EDU/about", None],
                        "city": "X", "state": "CA", "unitid": [1, 2, 3], "fit_score": 50.0, "cs_students_eb": 10.0,
                        "opportunity": 5.0, "msi": 0, "pell_share": 0.5, "why": "x"})
    h = ce.hubspot_export(top)
    assert h["Company Domain Name"].tolist() == ["sjsu.edu", "fiu.edu", ""]
    assert h["Mission list"].tolist() == ["Yes"] * 3


# ---------- real College Scorecard data ----------

def test_real_all_known_partners_found(real_campus):
    campus, _ = real_campus
    assert campus.partner.sum() == 14      # 15 current seeds; Perimeter College is merged into Georgia State


def test_real_enrollment_based_msi_fixes_blank_flags(real_campus):
    campus, _ = real_campus
    for school in ["Florida International University", "Miami Dade College"]:
        assert campus.loc[campus.name == school, "msi"].item() == 1


def test_real_scores_have_no_gaps(real_campus):
    _, s = real_campus
    assert s[["fit_score", "fit_low", "fit_high", "cs_students_eb", "why"]].notna().all().all()
    assert (s.fit_low <= s.fit_high).all() and s.unitid.is_unique


def test_real_model_beats_random_and_holds_up_for_small_partners(real_campus):
    campus, _ = real_campus
    assert ce.recovery_check(campus, repeats=5)["median"] > 0.8
    loo = ce.leave_one_out_check(campus, seeds=2)
    assert loo[loo.cs_size_percentile < 90].fit_minus_size.mean() > 0


def test_real_output_files_are_consistent(root):
    top = pd.read_csv(root / "data/top_targets.csv")
    allp = pd.read_csv(root / "data/all_scored.csv")
    hs = pd.read_csv(root / "data/hubspot_import.csv")
    partners = set(allp.loc[allp.partner == 1, "unitid"])
    assert len(top) == 100 and not set(top.unitid) & partners
    assert top.opportunity.is_monotonic_decreasing
    assert hs["IPEDS Unit ID"].is_unique and not set(hs["IPEDS Unit ID"]) & partners
    dom = hs["Company Domain Name"].dropna()
    assert dom.str.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}").all()
    assert (hs["Why this school"].str.len() > 20).all()


def test_real_blind_test_on_later_found_partners(root):
    import blind_test
    raw = pd.read_csv(root / "raw/Most-Recent-Cohorts-Institution.csv", low_memory=False,
                      na_values=["NULL", "PrivacySuppressed"]) if (root / "raw/Most-Recent-Cohorts-Institution.csv").exists() else None
    if raw is None:
        import pytest; pytest.skip("Scorecard file not available")
    res = blind_test.run(raw, pd.read_csv(root / "data/partners_seed.csv"), boot=3)
    assert len(res) == 3
    assert (res.fit_score > 80).all()          # model trained without them still rates them as strong fits
    assert res.fit_minus_size.mean() > 10      # and better than size alone would


def test_explanations_add_up_to_the_model_log_odds():
    df = demo()
    scored, _ = ce.pu_fit_scores(df, boot=3)
    expl, rho = ce.explain_fit(scored)
    m = ce._model().fit(scored[ce.FEATURES].to_numpy(), scored["partner"].to_numpy())
    logit = m.decision_function(scored[ce.FEATURES].to_numpy())
    intercept = m.named_steps["logisticregression"].intercept_[0]
    total = expl.filter(like="c_").sum(axis=1).to_numpy() + intercept
    assert np.allclose(total, logit, atol=0.01)            # exact decomposition (up to rounding)
    assert rho > 0.8                                       # the explained model tracks the published score
