"""
Earnings gap: where would CodePath's career outcomes add the most?

College Scorecard's field-of-study file reports the median earnings of each college's graduates by program. For the
computer and information sciences programs (CIP 11.xx) at each college, this compares graduates' median earnings
with the median for the same credential in the same state. Colleges whose CS graduates earn well below their state's
CS median are where CodePath's outcomes (a $95,000 median first-year salary for graduates, per its 2025 impact report)
represent the biggest lift, which is both a mission story and a funder story.

  cs_earn           median earnings of the college's CS graduates (latest cohort available: 4 years after
                    completion if reported, else 1 year), across its CS programs at the main credential level
  state_median      median of cs_earn across colleges in the same state and credential level
  gap_vs_state      state_median - cs_earn (positive = graduates earn less than their state's CS norm)
  gap_index         percentile (0-1) of gap_vs_state among colleges with data
  impact_opp        opportunity x (0.8 + 0.4 x gap_index): up to 20% more weight where the gap is largest

Data: College Scorecard "Most Recent Field of Study" file (https://collegescorecard.ed.gov/data/), downloaded by the
GitHub Actions workflow. Earnings are suppressed for small cohorts; those colleges get gap_index 0.5 (neutral).

Usage: python3 earnings_gap.py --download --out data/
       python3 earnings_gap.py --fos Most-Recent-Cohorts-Field-of-Study.csv --out data/
"""
import argparse
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

UA = {"User-Agent": "codepath-recruiting-intelligence research (github.com/Vihaankhandelwal; vihaan.khandelwal@sjsu.edu)"}
EARN_4 = ["EARN_MDN_4YR", "EARN_MDN_HI_2YR", "MD_EARN_WNE_4YR"]
EARN_1 = ["EARN_MDN_1YR", "EARN_MDN_HI_1YR", "MD_EARN_WNE_1YR"]
LEVEL = {1: "certificate", 2: "associate", 3: "bachelor's", 5: "master's"}


def num(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace(",", ""), errors="coerce").to_numpy()


def first_col(df, names):
    return next((c for c in names if c in df.columns), None)


def cs_earnings(fos: pd.DataFrame) -> pd.DataFrame:
    """One row per college: median CS graduate earnings at its main CS credential level."""
    f = fos.rename(columns=str.upper).copy()
    cip = f["CIPCODE"].astype(str).str.replace(".", "", regex=False).str.zfill(4)
    f = f[cip.str.startswith("11")].copy()
    c4, c1 = first_col(f, EARN_4), first_col(f, EARN_1)
    f["e4"] = num(f[c4]) if c4 else np.nan
    f["e1"] = num(f[c1]) if c1 else np.nan
    f["cs_earn"] = np.where(np.isfinite(f["e4"]), f["e4"], f["e1"])
    f["horizon"] = np.where(np.isfinite(f["e4"]), "4 years", np.where(np.isfinite(f["e1"]), "1 year", ""))
    f["CREDLEV"] = pd.to_numeric(f["CREDLEV"], errors="coerce")
    f = f[f["CREDLEV"].isin([2, 3]) & np.isfinite(f["cs_earn"])]
    # main credential: bachelor's where offered, otherwise associate
    f = f.sort_values(["UNITID", "CREDLEV"], ascending=[True, False])
    top = f.groupby("UNITID")["CREDLEV"].transform("max")
    f = f[f["CREDLEV"] == top]
    g = f.groupby("UNITID").agg(cs_earn=("cs_earn", "median"), credential=("CREDLEV", "first"),
                                horizon=("horizon", "first"), programs=("cs_earn", "size")).reset_index()
    g["credential"] = g["credential"].map(LEVEL)
    g = g.rename(columns={"UNITID": "unitid"})
    g["unitid"] = pd.to_numeric(g["unitid"], errors="coerce").astype("Int64")
    return g.dropna(subset=["unitid"])


def build(scored: pd.DataFrame, earn: pd.DataFrame) -> pd.DataFrame:
    scored = scored.assign(unitid=pd.to_numeric(scored["unitid"], errors="coerce").astype("Int64"))
    df = scored[["unitid", "name", "state", "opportunity", "partner"]].merge(earn, on="unitid", how="left")
    df["state_median"] = df.groupby(["state", "credential"])["cs_earn"].transform("median")
    df["national_median"] = df.groupby("credential")["cs_earn"].transform("median")
    # states with fewer than 3 reporting colleges at a level fall back to the national median
    n_state = df.groupby(["state", "credential"])["cs_earn"].transform("count")
    df.loc[n_state < 3, "state_median"] = df.loc[n_state < 3, "national_median"]
    df["gap_vs_state"] = (df["state_median"] - df["cs_earn"]).round(0)
    df["gap_vs_codepath"] = (95000 - df["cs_earn"]).clip(lower=0).round(0)
    df["gap_index"] = df["gap_vs_state"].rank(pct=True).round(3).fillna(0.5)
    df["impact_opp"] = (df["opportunity"] * (0.8 + 0.4 * df["gap_index"])).round(1)
    return df


def download(dest: Path) -> Path:
    import requests
    dest.mkdir(parents=True, exist_ok=True)
    urls = []
    for page in ("https://collegescorecard.ed.gov/data/", "https://collegescorecard.ed.gov/data/documentation/"):
        try:
            html = requests.get(page, headers=UA, timeout=60).text
            urls += re.findall(r"https://[^\"'\s]+Field-of-Study[^\"'\s]*\.zip", html)
        except Exception as e:
            print(f"{page}: {type(e).__name__}")
    urls += ["https://ed-public-download.scorecard.network/downloads/Most-Recent-Cohorts-Field-of-Study.zip"]
    browser = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
               "Referer": "https://collegescorecard.ed.gov/data/"}
    for url in dict.fromkeys(urls):
        r = requests.get(url, headers=browser, timeout=600)
        print(f"{url}: HTTP {r.status_code}")
        if r.ok and r.content[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(r.content))
            name = max((n for n in z.namelist() if n.lower().endswith(".csv")), key=lambda n: z.getinfo(n).file_size)
            out = dest / Path(name).name
            out.write_bytes(z.read(name))
            return out
    return api_download(dest)


def _walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{prefix}.{k}" if prefix else k)
    else:
        yield prefix, obj


def api_rows(results) -> list[dict]:
    """Flatten College Scorecard API results into field-of-study rows (UNITID, CIPCODE, CREDLEV, earnings)."""
    out = []
    for school in results:
        progs = school.get("latest.programs.cip_4_digit") or []
        for p in progs:
            flat = dict(_walk(p))
            row = {"UNITID": school.get("id"), "CIPCODE": flat.get("code"), "CREDLEV": flat.get("credential.level")}
            for k, v in flat.items():
                if v is None or "median" not in k or "earnings" not in k:
                    continue
                if re.search(r"4_yr\.overall_median", k) and "EARN_MDN_4YR" not in row:
                    row["EARN_MDN_4YR"] = v
                elif re.search(r"1_yr\.overall_median", k) and "EARN_MDN_1YR" not in row:
                    row["EARN_MDN_1YR"] = v
            out.append(row)
    return out


def api_download(dest: Path, scored: str = "data/all_scored.csv") -> Path:
    """Fallback: the College Scorecard API (api.data.gov), 100 colleges per request.
    Uses SCORECARD_API_KEY if set, otherwise DEMO_KEY (enough for one monthly run)."""
    import os, time, requests
    key = os.environ.get("SCORECARD_API_KEY") or "DEMO_KEY"
    ids = pd.read_csv(scored, usecols=["unitid"])["unitid"].dropna().astype(int).tolist()
    rows = []
    for i in range(0, len(ids), 100):
        params = {"api_key": key, "id": ",".join(map(str, ids[i:i + 100])), "per_page": 100,
                  "fields": "id,latest.programs.cip_4_digit"}
        r = None
        # DEMO_KEY is shared and runs out fast: retry briefly, then stop and keep the last saved data
        waits = (0, 30, 60, 300, 900) if key != "DEMO_KEY" else (0, 30)
        for wait in waits:
            time.sleep(wait)
            try:
                r = requests.get("https://api.data.gov/ed/collegescorecard/v1/schools", params=params, headers=UA, timeout=120)
            except requests.RequestException as e:
                print(f"Scorecard API: {type(e).__name__}, retrying"); continue
            if r.status_code != 429:
                break
        if r is not None and r.status_code == 429 and key == "DEMO_KEY":
            raise SystemExit("Scorecard API: DEMO_KEY rate limit reached; add a SCORECARD_API_KEY secret "
                             "(free at https://api.data.gov/signup) and rerun")
        if r is None or not r.ok:
            print(f"Scorecard API: gave up on colleges {i + 1}-{i + 100}"); continue
        if not r.ok:
            print(f"Scorecard API: HTTP {r.status_code}"); continue
        rows += api_rows(r.json().get("results", []))
        time.sleep(1)
    if not rows:
        raise SystemExit("Could not get College Scorecard field-of-study data")
    out = dest / "fos_api.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Scorecard API: {len(rows):,} program rows")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--scored", default="data/all_scored.csv")
    ap.add_argument("--fos"); ap.add_argument("--download", action="store_true")
    ap.add_argument("--cache", default="raw/fos"); ap.add_argument("--out", default="data/")
    a = ap.parse_args()
    path = download(Path(a.cache)) if a.download else a.fos
    use = ["UNITID", "CIPCODE", "CREDLEV"] + EARN_4 + EARN_1
    fos = pd.read_csv(path, usecols=lambda c: c.upper() in use, dtype=str, low_memory=False)
    df = build(pd.read_csv(a.scored), cs_earnings(fos))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "earnings_gap.csv", index=False)
    print(f"CS graduate earnings for {df.cs_earn.notna().sum():,} of {len(df):,} colleges; "
          f"national median for bachelor's programs: ${df.loc[df.credential == "bachelor's", 'cs_earn'].median():,.0f}")


if __name__ == "__main__":
    main()
