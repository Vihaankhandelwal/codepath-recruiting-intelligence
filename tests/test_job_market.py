"""Job-market layer, on a small fixture in the real OEWS and Census shapefile formats."""
import pandas as pd
import pytest

shapefile = pytest.importorskip("shapefile")
pytest.importorskip("shapely")
import job_market as jm  # noqa: E402


@pytest.fixture
def cbsa_shp(tmp_path):
    w = shapefile.Writer(str(tmp_path / "cbsa"), shapeType=shapefile.POLYGON)
    w.field("CBSAFP", "C", 5); w.field("NAME", "C", 60); w.field("LSAD", "C", 2)
    w.poly([[[-122.6, 37.2], [-121.7, 37.2], [-121.7, 38.0], [-122.6, 38.0], [-122.6, 37.2]]]); w.record("41860", "San Francisco-Oakland-Fremont, CA", "M1")
    w.poly([[[-98.0, 29.2], [-97.4, 29.2], [-97.4, 30.6], [-98.0, 30.6], [-98.0, 29.2]]]); w.record("12420", "Austin-Round Rock, TX", "M1")
    w.close()
    return tmp_path / "cbsa.shp"


def oews():
    rows = []
    for area, title, sw in [("41860", "San Francisco-Oakland-Fremont, CA", "120000"), ("12420", "Austin-Round Rock, TX", "30,000")]:
        rows += [{"AREA": area, "AREA_TITLE": title, "OCC_CODE": "15-1252", "TOT_EMP": sw, "JOBS_1000": "40.1", "A_MEDIAN": "#"},
                 {"AREA": area, "AREA_TITLE": title, "OCC_CODE": "15-1212", "TOT_EMP": "**", "JOBS_1000": "2.0", "A_MEDIAN": "120000"},
                 {"AREA": area, "AREA_TITLE": title, "OCC_CODE": "11-1011", "TOT_EMP": "5000", "JOBS_1000": "1", "A_MEDIAN": "200000"}]
    return pd.DataFrame(rows)


def test_tech_totals_skip_suppressed_values_and_non_tech_jobs():
    m = jm.tech_by_metro(oews()).set_index("cbsa")
    assert m.loc["41860", "tech_jobs"] == 120000           # '**' ignored, CEO row excluded
    assert m.loc["12420", "tech_jobs"] == 30000            # comma parsed
    assert pd.isna(m.loc["41860", "sw_dev_median_wage"])   # '#' (capped wage) becomes missing


def test_colleges_matched_by_polygon_then_nearest_within_limit(cbsa_shp):
    areas = jm.load_cbsa(cbsa_shp)
    col = pd.DataFrame({"lat": [37.87, 30.28, 37.0, 44.0], "lon": [-122.26, -97.74, -122.0, -100.0]})
    codes = jm.assign_metro(col, areas, max_miles=40).tolist()
    assert codes[:2] == ["41860", "12420"]                 # inside the polygons
    assert codes[2] == "41860"                             # ~14 miles south of the box: nearest within 40 miles
    assert codes[3] is None                                # far from everything


def test_job_aware_score_rewards_strong_local_hiring(cbsa_shp):
    scored = pd.DataFrame({"unitid": [1, 2, 3], "name": ["A", "B", "C"], "state": ["CA", "TX", "SD"],
                           "opportunity": [100.0, 100.0, 100.0], "partner": [0, 0, 0],
                           "lat": [37.87, 30.28, 44.0], "lon": [-122.26, -97.74, -100.0]})
    df = jm.build(scored, jm.tech_by_metro(oews()), jm.assign_metro(scored, jm.load_cbsa(cbsa_shp)))
    a, b, c = df.job_aware_opp
    assert a > b > c and c == 75.0                         # no metro -> 0.75 x opportunity
    assert df.job_index.between(0, 1).all()


def test_bls_api_series_ids_and_parsing():
    sid = jm.series_id("41860", "15-1252", "01")
    assert sid == "OEUM004186000000015125201" and len(sid) == 25
    calls = []

    def fake_post(body):
        calls.append(body)
        return {"status": "REQUEST_SUCCEEDED", "Results": {"series": [
            {"seriesID": s, "data": [{"year": "2025", "value": "1,234" if s.endswith("01") else "-"}]} for s in body["seriesid"]]}}
    df = jm.oews_from_api({f"{i:05d}": f"Metro {i}" for i in range(30)}, key=None, post=fake_post)
    assert len(calls) == 2 and all(len(c["seriesid"]) <= 25 for c in calls)   # 30 series, 25 per query without a key
    assert len(df) == 30 and (df.TOT_EMP == 1234).all() and df.AREA.iloc[0] == "00000"
    m = jm.tech_by_metro(df)
    assert m.tech_jobs.sum() == 30 * 1234
