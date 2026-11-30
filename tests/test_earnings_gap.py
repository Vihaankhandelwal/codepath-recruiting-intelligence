"""Earnings gap on a fixture in the Field of Study file's layout."""
import pandas as pd

import earnings_gap as eg


def fos():
    rows = []
    for uid, cred, e4, e1 in [(1, 3, "60000", ""), (1, 2, "40000", ""), (2, 3, "PrivacySuppressed", "70000"),
                              (3, 3, "90000", ""), (4, 3, "100000", ""), (5, 2, "45000", ""), (6, 3, "", "")]:
        rows.append({"UNITID": uid, "CIPCODE": "1107", "CREDLEV": cred, "EARN_MDN_4YR": e4, "EARN_MDN_1YR": e1})
    rows.append({"UNITID": 3, "CIPCODE": "5203", "CREDLEV": 3, "EARN_MDN_4YR": "30000", "EARN_MDN_1YR": ""})  # not CS
    return pd.DataFrame(rows)


def test_cs_programs_main_credential_and_suppression():
    e = eg.cs_earnings(fos()).set_index("unitid")
    assert e.loc[1, "cs_earn"] == 60000 and e.loc[1, "credential"] == "bachelor's"   # bachelor's preferred
    assert e.loc[2, "cs_earn"] == 70000 and e.loc[2, "horizon"] == "1 year"           # suppressed 4-yr -> 1-yr
    assert e.loc[3, "cs_earn"] == 90000                                               # business program ignored
    assert e.loc[5, "credential"] == "associate"
    assert 6 not in e.index                                                            # nothing reported


def test_gap_against_state_median_and_neutral_default():
    scored = pd.DataFrame({"unitid": [1, 2, 3, 4, 5, 6], "name": list("ABCDEF"), "state": ["CA"] * 4 + ["TX", "TX"],
                           "opportunity": [100.0] * 6, "partner": [0] * 6})
    d = eg.build(scored, eg.cs_earnings(fos())).set_index("unitid")
    assert d.loc[1, "state_median"] == 80000 and d.loc[1, "gap_vs_state"] == 20000       # CA bachelor's median
    assert d.loc[4, "gap_vs_state"] == -20000 and d.loc[1, "gap_index"] > d.loc[4, "gap_index"]
    assert d.loc[5, "state_median"] == d.loc[5, "national_median"]                      # too few TX colleges
    assert d.loc[6, "gap_index"] == 0.5 and d.loc[6, "impact_opp"] == 100.0              # no data -> neutral
    assert d.loc[1, "gap_vs_codepath"] == 35000


def test_api_rows_flatten():
    from earnings_gap import api_rows, cs_earnings
    import pandas as pd
    res = [{"id": 1, "latest.programs.cip_4_digit": [
        {"code": "1107", "credential": {"level": 3}, "earnings": {"4_yr": {"overall_median_earnings": 90000},
                                                                   "1_yr": {"overall_median_earnings": 60000}}},
        {"code": "5203", "credential": {"level": 3}, "earnings": {"4_yr": {"overall_median_earnings": 50000}}}]}]
    rows = api_rows(res)
    assert rows[0]["EARN_MDN_4YR"] == 90000 and rows[0]["CREDLEV"] == 3
    g = cs_earnings(pd.DataFrame(rows).astype(str))
    assert g.cs_earn.iloc[0] == 90000 and g.credential.iloc[0] == "bachelor's"
