import pandas as pd, pytest
import validate as v

TODAY = "2026-11-28"


def good_app(**over):
    d = {"applicant_id": ["a1", "a2"], "started_at": ["2026-10-01", "2026-10-02"], "submitted_at": ["2026-10-03", None],
         "unsubscribed": [0, 1]}
    d.update(over)
    return pd.DataFrame(d)


def problems(fn, df, **kw):
    with pytest.raises(v.InputError) as e:
        fn(df, **kw)
    return " | ".join(e.value.problems)


def test_all_templates_pass(root):
    t = root / "templates"
    v.applicants(t / "applicants_template.csv", today=TODAY)
    v.sent(t / "reminders_sent_template.csv", today=TODAY)
    v.test_results(t / "test_results_template.csv")
    v.touchpoints(t / "touchpoints_template.csv", today=TODAY)
    v.holdout(t / "holdout_template.csv")


def test_good_applicants_parse_dates():
    out = v.applicants(good_app(), today=TODAY)
    assert str(out.started_at.dtype).startswith("datetime64") and out.enrolled_at.isna().all()


@pytest.mark.parametrize("col", ["email", "student_name", "phone_number", "first_name"])
def test_refuses_personal_data_columns(col):
    assert "personal-data" in problems(v.applicants, good_app(**{col: ["x", "y"]}), today=TODAY)


def test_refuses_emails_hidden_in_other_columns():
    assert "emails or phone" in problems(v.applicants, good_app(notes=["ok", "reach me at sam@school.edu"]), today=TODAY)


def test_catches_funnel_out_of_order_and_bad_dates():
    assert "submitted_at before started_at" in problems(v.applicants, good_app(submitted_at=["2026-09-01", None]), today=TODAY)
    assert "submitted_at but no started_at" in problems(v.applicants, good_app(started_at=[None, "2026-10-02"]), today=TODAY)
    assert "unreadable date" in problems(v.applicants, good_app(started_at=["Oct first", "2026-10-02"]), today=TODAY)
    assert "after 2026-11-28" in problems(v.applicants, good_app(started_at=["2027-05-01", "2026-10-02"],
                                                                 submitted_at=[None, None]), today=TODAY)


def test_catches_missing_columns_duplicates_and_empty():
    assert "missing column" in problems(v.applicants, good_app().drop(columns="started_at"), today=TODAY)
    assert "duplicate" in problems(v.applicants, good_app(applicant_id=["a1", "a1"]), today=TODAY)
    assert "no rows" in problems(v.applicants, good_app().iloc[0:0], today=TODAY)
    assert "0 or 1" in problems(v.applicants, good_app(unsubscribed=[0, 2]), today=TODAY)


def test_test_results_checks():
    ok = pd.DataFrame({"group": ["control", "variant"], "sent": [100, 100], "converted": [50, 60]})
    v.test_results(ok)
    assert "no row with group = control" in problems(v.test_results, ok.assign(group=["a", "b"]))
    assert "more than sent" in problems(v.test_results, ok.assign(converted=[50, 160]))
    assert "whole numbers" in problems(v.test_results, ok.assign(sent=[100, -1]))


def test_touchpoints_checks():
    tp = pd.DataFrame({"applicant_id": ["a", "a", "b"], "timestamp": ["2026-10-01"] * 3,
                       "channel": ["Email", "instagram", "email"], "enrolled": [1, 1, 0]})
    assert set(v.touchpoints(tp, today=TODAY).channel) == {"email", "instagram"}
    assert "enrolled = 0 on some rows" in problems(v.touchpoints, tp.assign(enrolled=[1, 0, 0]), today=TODAY)
    assert "at least 2 different channels" in problems(v.touchpoints, tp.assign(channel="email"), today=TODAY)
    assert "no enrolled" in problems(v.touchpoints, tp.assign(enrolled=0), today=TODAY)


def test_holdout_checks():
    h = pd.DataFrame({"unitid": range(12), "arm": ["treat", "holdout"] * 6, "enrollments_per_100_cs": [2.0] * 12})
    v.holdout(h)
    assert "fewer than 5" in problems(v.holdout, h.head(4))
    assert "'treat' or 'holdout'" in problems(v.holdout, h.assign(arm=["treat", "control"] * 6))
