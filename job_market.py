"""
Local job-market layer: how much early-career tech hiring is near each college?

A college is a better place to recruit when its graduates can get hired nearby. This joins every scored college to
its metro area and to that metro's tech employment from the U.S. Bureau of Labor Statistics' Occupational Employment
and Wage Statistics (OEWS, metropolitan file), then adds a job-aware version of the opportunity score.

Data (both public, downloaded by the GitHub Actions workflow because they are blocked from some sandboxes):
  OEWS metro data   BLS Public Data API v2 (api.bls.gov), series OEUM{area}000000{occ}{type}, latest year. Without a
                    key: software developer employment for every metro (BLS allows 25 queries a day). With a free key
                    in BLS_API_KEY: all six tech occupations plus the software developer median wage. The bulk file
                    (oesm{YY}ma.zip) is tried first; bls.gov blocks it from cloud servers, so the API is the usual path.
  Metro boundaries  https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_cbsa_500k.zip  (Census CBSAs)

Matching: point-in-polygon on the college's coordinates; colleges outside every metro or micro area are matched to
the nearest one within 40 miles, otherwise left unmatched (treated as having no nearby tech job base).

Tech occupations (SOC): software developers 15-1252, software QA 15-1253, web developers 15-1254, computer systems
analysts 15-1211, information security analysts 15-1212, data scientists 15-2051.

  job_index      percentile (0-1) of log tech employment among matched colleges' metros
  job_aware_opp  opportunity x (0.75 + 0.5 x job_index): up to 25% more or less weight for strong or weak local hiring

Usage:
  python3 job_market.py --download --out data/                    (fetches both files, then runs)
  python3 job_market.py --oews MSA_M2025_dl.xlsx --cbsa cb_2023_us_cbsa_500k.zip --out data/
"""
import argparse
import io
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TECH = {"15-1252": "software_developers", "15-1253": "software_qa", "15-1254": "web_developers",
        "15-1211": "systems_analysts", "15-1212": "infosec_analysts", "15-2051": "data_scientists"}
UA = {"User-Agent": "codepath-recruiting-intelligence research (github.com/Vihaankhandelwal; vihaan.khandelwal@sjsu.edu)",
      "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
CBSA_URL = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_cbsa_500k.zip"


def num(s):
    """OEWS uses '*', '**', '#' and '~' for suppressed or capped values."""
    return pd.to_numeric(pd.Series(s).astype(str).str.replace(",", "").str.strip(), errors="coerce")


def tech_by_metro(oews: pd.DataFrame) -> pd.DataFrame:
    """One row per metro: total tech employment, jobs per 1,000, and the software developer median wage."""
    o = oews.rename(columns=str.upper)
    o = o[o["OCC_CODE"].isin(TECH)].copy()
    o["AREA"] = o["AREA"].astype(str).str.zfill(5)
    o["TOT_EMP"], o["JOBS_1000"], o["A_MEDIAN"] = num(o["TOT_EMP"]).values, num(o["JOBS_1000"]).values, num(o["A_MEDIAN"]).values
    g = o.groupby(["AREA", "AREA_TITLE"], as_index=False).agg(tech_jobs=("TOT_EMP", "sum"), tech_jobs_per_1000=("JOBS_1000", "sum"),
                                                              occupations=("TOT_EMP", lambda x: int(x.notna().sum())))
    sw = o[o["OCC_CODE"] == "15-1252"][["AREA", "A_MEDIAN"]].rename(columns={"A_MEDIAN": "sw_dev_median_wage"})
    return g.merge(sw, on="AREA", how="left").rename(columns={"AREA": "cbsa", "AREA_TITLE": "metro"})


def load_cbsa(path):
    """Census CBSA shapefile (zip or .shp) -> list of (cbsa code, name, shapely geometry)."""
    import shapefile
    from shapely.geometry import shape
    if str(path).endswith(".zip"):
        z = zipfile.ZipFile(path)
        base = [n[:-4] for n in z.namelist() if n.endswith(".shp")][0]
        r = shapefile.Reader(shp=io.BytesIO(z.read(base + ".shp")), dbf=io.BytesIO(z.read(base + ".dbf")),
                             shx=io.BytesIO(z.read(base + ".shx")))
    else:
        r = shapefile.Reader(str(path))
    fields = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(fields, sr.record))
        out.append((str(rec["CBSAFP"]).zfill(5), rec.get("NAME", ""), shape(sr.shape.__geo_interface__), rec.get("LSAD", "M1")))
    return out


def assign_metro(colleges: pd.DataFrame, areas, max_miles: float = 40.0) -> pd.Series:
    """CBSA code for each college: containing area, else nearest area within max_miles, else None."""
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    geoms = [a[2] for a in areas]
    tree = STRtree(geoms)
    out = []
    for lat, lon in zip(colleges["lat"], colleges["lon"]):
        if pd.isna(lat) or pd.isna(lon):
            out.append(None); continue
        p = Point(lon, lat)
        hit = [i for i in tree.query(p) if geoms[i].contains(p)]
        if hit:
            out.append(areas[hit[0]][0]); continue
        i = tree.nearest(p)
        deg = geoms[i].distance(p)  # degrees; convert with the latitude-corrected mean of both axes
        mi = deg * 69.0 * (1 + math.cos(math.radians(lat))) / 2
        out.append(areas[i][0] if mi <= max_miles else None)
    return pd.Series(out, index=colleges.index, dtype=object)


def build(scored: pd.DataFrame, metro: pd.DataFrame, cbsa_codes: pd.Series) -> pd.DataFrame:
    df = scored[["unitid", "name", "state", "opportunity", "partner"]].copy()
    df["cbsa"] = cbsa_codes.values
    df = df.merge(metro, on="cbsa", how="left")
    lj = np.log1p(df["tech_jobs"])
    df["job_index"] = lj.rank(pct=True).fillna(0).round(3)
    df.loc[df["tech_jobs"].isna(), "job_index"] = 0.0
    df["job_aware_opp"] = (df["opportunity"] * (0.75 + 0.5 * df["job_index"])).round(1)
    return df


API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


def series_id(cbsa: str, occ: str, dtype: str) -> str:
    """OEWS series: OEU + M (metro) + 7-digit area + 000000 (all industries) + 6-digit SOC + 2-digit data type."""
    return f"OEUM{str(cbsa).zfill(7)}000000{occ.replace('-', '')}{dtype}"


def parse_api(payload: dict) -> list:
    """BLS API response -> rows of (area, occ, dtype, value); missing or footnoted values are skipped."""
    rows = []
    for ser in payload.get("Results", {}).get("series", []):
        sid, data = ser.get("seriesID", ""), ser.get("data", [])
        if len(sid) != 25 or not data:
            continue
        val = num([data[0].get("value")]).iloc[0]
        if pd.notna(val):
            rows.append((sid[4:11].lstrip("0").zfill(5), f"{sid[17:19]}-{sid[19:23]}", sid[23:25], float(val)))
    return rows


def oews_from_api(metros: dict, key: str | None = None, post=None) -> pd.DataFrame:
    """Query the BLS API for every metro; returns rows in the OEWS file's column layout."""
    import requests
    post = post or (lambda body: requests.post(API, json=body, headers=UA, timeout=120).json())
    occs = list(TECH) if key else ["15-1252"]
    types = ["01", "13"] if key else ["01"]
    ids = [series_id(c, o, t) for c in metros for o in occs for t in types]
    size = 50 if key else 25
    rows = []
    for i in range(0, len(ids), size):
        body = {"seriesid": ids[i:i + size], "latest": True}
        if key:
            body["registrationkey"] = key
        res = post(body)
        if res.get("status") != "REQUEST_SUCCEEDED" and not res.get("Results"):
            print(f"BLS API: {res.get('status')} {res.get('message')}")
            if "threshold" in " ".join(map(str, res.get("message", []))).lower():
                break
        rows += parse_api(res)
    df = pd.DataFrame(rows, columns=["AREA", "OCC_CODE", "TYPE", "VALUE"])
    if df.empty:
        return pd.DataFrame(columns=["AREA", "AREA_TITLE", "OCC_CODE", "TOT_EMP", "JOBS_1000", "A_MEDIAN"])
    wide = df.pivot_table(index=["AREA", "OCC_CODE"], columns="TYPE", values="VALUE", aggfunc="first").reset_index()
    return pd.DataFrame({"AREA": wide.AREA, "AREA_TITLE": wide.AREA.map(metros), "OCC_CODE": wide.OCC_CODE,
                         "TOT_EMP": wide.get("01"), "JOBS_1000": np.nan, "A_MEDIAN": wide.get("13")})


def download(dest: Path):
    import requests
    dest.mkdir(parents=True, exist_ok=True)
    oews = None
    for yy in ("25", "24", "23"):
        url = f"https://www.bls.gov/oes/special-requests/oesm{yy}ma.zip"
        r = requests.get(url, headers=UA, timeout=120)
        if r.ok and r.content[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(r.content))
            name = [n for n in z.namelist() if n.lower().endswith((".xlsx", ".xls")) and "msa" in n.lower()][0]
            oews = dest / Path(name).name
            oews.write_bytes(z.read(name))
            print(f"OEWS: {url} -> {oews.name}")
            break
        print(f"OEWS {url}: HTTP {r.status_code}")
    r = requests.get(CBSA_URL, headers=UA, timeout=180); r.raise_for_status()
    cbsa = dest / "cb_2023_us_cbsa_500k.zip"; cbsa.write_bytes(r.content)
    if oews is None:
        import os
        metros = {c: n for c, n, _, lsad in load_cbsa(cbsa) if lsad == "M1"}
        key = os.environ.get("BLS_API_KEY") or None
        print(f"Using the BLS API for {len(metros)} metro areas ({'with' if key else 'without'} a key)")
        df = oews_from_api(metros, key)
        if df.empty:
            raise SystemExit("No OEWS data from bls.gov or the BLS API")
        oews = dest / "oews_from_api.csv"; df.to_csv(oews, index=False)
    return oews, cbsa


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--scored", default="data/all_scored.csv")
    ap.add_argument("--oews"); ap.add_argument("--cbsa")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--cache", default="raw/job_market")
    ap.add_argument("--out", default="data/")
    a = ap.parse_args()
    if a.download:
        a.oews, a.cbsa = download(Path(a.cache))
    oews = pd.read_excel(a.oews) if str(a.oews).endswith(("xlsx", "xls")) else pd.read_csv(a.oews)
    metro = tech_by_metro(oews)
    scored = pd.read_csv(a.scored)
    codes = assign_metro(scored, load_cbsa(a.cbsa))
    df = build(scored, metro, codes)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "job_market.csv", index=False)
    m = df["tech_jobs"].notna()
    print(f"{m.sum():,} of {len(df):,} colleges matched to a metro with tech employment data; "
          f"{df.loc[m, 'cbsa'].nunique()} metros")


if __name__ == "__main__":
    main()
