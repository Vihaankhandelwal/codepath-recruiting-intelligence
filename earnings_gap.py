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
    return g.rename(columns={"UNITID": "unitid"})


def build(scored: pd.DataFrame, earn: pd.DataFrame) -> pd.DataFrame:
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
    for url in dict.fromkeys(urls):
        r = requests.get(url, headers=UA, timeout=600)
        print(f"{url}: HTTP {r.status_code}")
        if r.ok and r.content[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(r.content))
            name = max((n for n in z.namelist() if n.lower().endswith(".csv")), key=lambda n: z.getinfo(n).file_size)
            out = dest / Path(name).name
            out.write_bytes(z.read(name))
            return out
    raise SystemExit("Could not download the College Scorecard field-of-study file")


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
