"""
Funder prospects: which foundations should CodePath pitch next?

About 79% of CodePath's revenue comes from grants and contributions (FY2025 audited financials). Foundations must
list the grants they make on their public IRS returns: private foundations on Form 990-PF, grant-making charities on
Schedule I of Form 990. This reads the IRS's bulk e-file XML, keeps every grant to CodePath or to a peer nonprofit
that serves similar students, and ranks the foundations that fund peers but not CodePath.

Ranking is link prediction on the funder-to-nonprofit graph (item-based collaborative filtering):
  sim(peer, CodePath)  cosine similarity of the two nonprofits' funder sets: peers that share CodePath's funders are
                       "closer" to CodePath. If CodePath has fewer than 3 funders in the data, a prior based on mission
                       closeness is used instead, and the output says so.
  score(funder)        sum over the peers it funds of log(1 + dollars) x sim(peer, CodePath), plus a small bonus for
                       funding several peers. Funders that already fund CodePath are listed separately.
                       Donor-advised fund sponsors and giving platforms (Fidelity Charitable, AmazonSmile, ...) pass
                       donors' choices through, so they are left out of the graph and the prospect list.

Data: IRS Form 990 series bulk downloads (https://www.irs.gov/charities-non-profits/form-990-series-downloads),
downloaded by the GitHub Actions workflow. Each zip is streamed and only returns that name a tracked nonprofit are
parsed. Grants are matched by recipient EIN where the return gives one, otherwise by name.

Usage: python3 funders.py --download --years 2025 2024 --out data/funders
       python3 funders.py --xml-dir some/folder/ --out data/funders      (offline: a folder of return XML files)
"""
import argparse
import io
import math
import re
import zipfile
try:  # IRS bulk zips use Deflate64, which the standard library cannot read
    import zipfile_deflate64  # noqa: F401  (patches zipfile)
except ImportError:
    pass
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

UA = {"User-Agent": "codepath-recruiting-intelligence research (github.com/Vihaankhandelwal; vihaan.khandelwal@sjsu.edu)"}

# Nonprofits tracked: CodePath plus peers serving similar students (CS / tech career access for underrepresented,
# low-income or first-generation learners). prior = mission closeness to CodePath, used only as a fallback.
NONPROFITS = {
    "CodePath":             {"ein": "815338932", "names": [r"code\s*path"], "prior": 1.0},
    "ColorStack":           {"ein": "", "names": [r"color\s*stack"], "prior": 0.9},
    "Code2040":             {"ein": "462015137", "names": [r"code\s*2040"], "prior": 0.85},
    "Rewriting the Code":   {"ein": "", "names": [r"rewriting the code"], "prior": 0.8},
    "Break Through Tech":   {"ein": "", "names": [r"break\s*through tech"], "prior": 0.8},
    "/dev/color":           {"ein": "", "names": [r"/?dev\s*/?\s*color\b"], "prior": 0.75},
    "Girls Who Code":       {"ein": "463178513", "names": [r"girls who code"], "prior": 0.7},
    "Black Girls CODE":     {"ein": "453223318", "names": [r"black girls code"], "prior": 0.65},
    "Kode With Klossy":     {"ein": "", "names": [r"kode with klossy"], "prior": 0.6},
    "Year Up":              {"ein": "043577223", "names": [r"\byear up\b"], "prior": 0.6},
    "Per Scholas":          {"ein": "133800143", "names": [r"per scholas"], "prior": 0.6},
    "NPower":               {"ein": "", "names": [r"\bnpower\b"], "prior": 0.55},
    "Hack.Diversity":       {"ein": "", "names": [r"hack\.?\s*diversity"], "prior": 0.55},
    "CodeNation":           {"ein": "", "names": [r"\bcode\s*nation\b"], "prior": 0.5},
    "AnitaB.org":           {"ein": "", "names": [r"anita\s*b\.?\s*org", r"anita borg"], "prior": 0.5},
    "Hispanic Heritage Foundation": {"ein": "", "names": [r"hispanic heritage foundation"], "prior": 0.45},
}
PATTERNS = {k: re.compile("|".join(v["names"]), re.I) for k, v in NONPROFITS.items()}
EINS = {v["ein"]: k for k, v in NONPROFITS.items() if v["ein"]}
QUICK = re.compile(rb"code\s*path|color\s*stack|code\s*2040|rewriting the code|break\s*through tech|dev\s*/?\s*color|"
                   rb"girls who code|black girls code|kode with klossy|year up|per scholas|npower|hack\.?\s*diversity|"
                   rb"code\s*nation|anita\s*b|anita borg|hispanic heritage foundation|" +
                   "|".join(EINS).encode(), re.I)


def _strip(root):
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def _t(el, path):
    x = el.find(path)
    return (x.text or "").strip() if x is not None and x.text else ""


def _amt(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return 0.0


def match(name: str, ein: str = "") -> str | None:
    if ein and ein in EINS:
        return EINS[ein]
    for k, rx in PATTERNS.items():
        if rx.search(name or ""):
            return k
    return None


def parse_return(xml: bytes) -> list[dict]:
    """Grants to tracked nonprofits in one e-filed return (990-PF or 990 Schedule I)."""
    if not QUICK.search(xml):
        return []
    root = _strip(ET.fromstring(xml))
    head = root.find("ReturnHeader/Filer")
    if head is None:
        return []
    filer = {"funder_ein": _t(head, "EIN"),
             "funder": _t(head, "BusinessName/BusinessNameLine1Txt") or _t(head, "BusinessName/BusinessNameLine1"),
             "funder_state": _t(head, "USAddress/StateAbbreviationCd") or _t(head, "USAddress/State"),
             "tax_year": _t(root, "ReturnHeader/TaxYr") or _t(root, "ReturnHeader/TaxYear"),
             "form": "990-PF" if root.find("ReturnData/IRS990PF") is not None else "990"}
    total = 0.0
    out = []
    pf = root.find("ReturnData/IRS990PF")
    if pf is not None:
        total = _amt(_t(pf, "SupplementaryInformationGrp/TotalGrantOrContriPdDurYrAmt")) or \
            _amt(_t(pf, "AnalysisOfRevenueAndExpenses/ContriPaidRevAndExpnssAmt"))
        for g in pf.iter("GrantOrContributionPdDurYrGrp"):
            name = " ".join(filter(None, [_t(g, "RecipientBusinessName/BusinessNameLine1Txt"), _t(g, "RecipientBusinessName/BusinessNameLine2Txt"), _t(g, "RecipientPersonNm")]))
            org = match(name)
            if org:
                out.append({"grantee": org, "recipient_name": name, "amount": _amt(_t(g, "Amt")),
                            "purpose": _t(g, "GrantOrContributionPurposeTxt"), "recipient_state": _t(g, "RecipientUSAddress/StateAbbreviationCd")})
    si = root.find("ReturnData/IRS990ScheduleI")
    if si is not None:
        rows = list(si.iter("RecipientTable"))
        total = total or sum(_amt(_t(r, "CashGrantAmt")) + _amt(_t(r, "NonCashAssistanceAmt")) for r in rows)
        for r in rows:
            name = " ".join(filter(None, [_t(r, "RecipientBusinessName/BusinessNameLine1Txt"), _t(r, "RecipientBusinessName/BusinessNameLine2Txt")]))
            org = match(name, _t(r, "RecipientEIN"))
            if org:
                out.append({"grantee": org, "recipient_name": name, "amount": _amt(_t(r, "CashGrantAmt")) + _amt(_t(r, "NonCashAssistanceAmt")),
                            "purpose": _t(r, "PurposeOfGrantTxt"), "recipient_state": _t(r, "USAddress/StateAbbreviationCd")})
    # a nonprofit's own return mentioning its name is not a grant to itself
    own = match(filer["funder"], filer["funder_ein"])
    return [{**filer, "total_giving": total, **g} for g in out if g["grantee"] != own]


def scan_zip(path_or_bytes) -> list[dict]:
    z = zipfile.ZipFile(path_or_bytes if not isinstance(path_or_bytes, bytes) else io.BytesIO(path_or_bytes))
    rows = []
    for n in z.namelist():
        if n.lower().endswith(".xml"):
            try:
                rows += parse_return(z.read(n))
            except ET.ParseError:
                continue
            except NotImplementedError:
                return rows + _scan_with_unzip(path_or_bytes)
    return rows


def _scan_with_unzip(path_or_bytes) -> list[dict]:
    """Fallback for zips Python cannot decompress: stream members through the system unzip tool."""
    import subprocess, tempfile
    if isinstance(path_or_bytes, bytes):
        tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False); tmp.write(path_or_bytes); tmp.close()
        path_or_bytes = tmp.name
    names = [n for n in zipfile.ZipFile(path_or_bytes).namelist() if n.lower().endswith(".xml")]
    rows = []
    for i in range(0, len(names), 500):
        for n in names[i:i + 500]:
            try:
                data = subprocess.run(["unzip", "-p", str(path_or_bytes), n], capture_output=True, check=True).stdout
                rows += parse_return(data)
            except (subprocess.CalledProcessError, ET.ParseError, FileNotFoundError):
                continue
    return rows


# Donor-advised fund sponsors, workplace-giving platforms and other pass-throughs: their grants follow individual
# donors' choices, so there is no program officer to pitch. They still count as CodePath funders (a gift is a gift),
# but they are left out of the funder graph and the prospect list.
PASS_THROUGH = re.compile(
    r"charitable gift (fund|trust)|charitable fund\b|giving fund|donor advised|philanthropy fund|philanthropic trust|"
    r"charitable endowment (program|fund)|global impact funding trust|amazonsmile|impactassets|online giving|"
    r"network for good|charities aid foundation|national christian charitable|natl christian charitable|"
    r"american endowment foundation|ayco charitable|benevity|cybergrants|givinga|bright funds|renaissance charitable|"
    r"jewish communal fund|tides foundation|your ?cause|endaoment|daffy|charityvest", re.I)


def is_pass_through(name) -> bool:
    return bool(PASS_THROUGH.search(str(name)))


def rank(grants: pd.DataFrame, min_funders_for_sim: int = 3) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """(prospects, current CodePath funders, method). Uses the latest tax year per funder-grantee pair."""
    g = grants.copy()
    g["amount"] = g["amount"].astype(float)
    g = g.sort_values("tax_year").groupby(["funder_ein", "grantee"], as_index=False).agg(
        funder=("funder", "last"), funder_state=("funder_state", "last"), amount=("amount", "sum"),
        total_giving=("total_giving", "max"), purpose=("purpose", "last"), years=("tax_year", lambda s: ", ".join(sorted(set(map(str, s))))))
    cur_all = g[g.grantee == "CodePath"]
    g = g[~g.funder.map(is_pass_through)]
    A = g.pivot_table(index="funder_ein", columns="grantee", values="amount", aggfunc="sum", fill_value=0.0)
    W = np.log1p(A)
    method = "prior (mission closeness)"
    sims = {k: v["prior"] for k, v in NONPROFITS.items()}
    if "CodePath" in W and (W["CodePath"] > 0).sum() >= min_funders_for_sim:
        cp = (W["CodePath"] > 0).astype(float)
        for col in W.columns:
            if col == "CodePath":
                continue
            v = (W[col] > 0).astype(float)
            den = math.sqrt(cp.sum() * v.sum())
            # blend the observed overlap with the prior so peers with few funders aren't zeroed out
            sims[col] = 0.7 * (float((cp * v).sum()) / den if den else 0.0) + 0.3 * NONPROFITS[col]["prior"]
        method = (f"funder overlap with CodePath ({int(cp.sum())} current funders that pick their own grantees), "
                  "blended 70/30 with mission prior; donor-advised funds and giving platforms left out")
    peers = [c for c in W.columns if c != "CodePath"]
    meta = g.groupby("funder_ein").agg(funder=("funder", "last"), funder_state=("funder_state", "last"),
                                       total_giving=("total_giving", "max"))
    current = set(W.index[W["CodePath"] > 0]) if "CodePath" in W else set()
    rows = []
    for ein, r in W.iterrows():
        funded = [p for p in peers if r[p] > 0]
        if not funded:
            continue
        score = sum(r[p] * sims.get(p, 0.3) for p in funded) + 2.0 * (len(funded) - 1)
        rows.append({"funder_ein": ein, "funder": meta.loc[ein, "funder"], "state": meta.loc[ein, "funder_state"],
                     "score": round(score, 2), "peers_funded": "; ".join(sorted(funded, key=lambda p: -A.loc[ein, p])),
                     "n_peers": len(funded), "to_peers": float(A.loc[ein, funded].sum()),
                     "largest_peer_grant": float(A.loc[ein, funded].max()), "total_giving": float(meta.loc[ein, "total_giving"] or 0),
                     "funds_codepath": ein in current,
                     "to_codepath": float(A.loc[ein, "CodePath"]) if "CodePath" in A else 0.0})
    allf = pd.DataFrame(rows).sort_values(["score", "funder_ein"], ascending=[False, True], kind="mergesort")  # stable order between runs
    cur = cur_all.sort_values(["amount", "funder"], ascending=[False, True], kind="mergesort")[["funder", "funder_state", "amount", "years", "purpose"]]
    return allf[~allf.funds_codepath].reset_index(drop=True), cur.reset_index(drop=True), method


def zip_links(year: int) -> list[str]:
    import requests
    html = requests.get("https://www.irs.gov/charities-non-profits/form-990-series-downloads", headers=UA, timeout=60).text
    links = re.findall(r"https://apps\.irs\.gov/pub/epostcard/990/xml/%d/[^\"'\s<>]+\.zip" % year, html)
    return list(dict.fromkeys(links))


def download_and_scan(years, cache: Path, limit: int | None = None) -> pd.DataFrame:
    import requests
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for y in years:
        links = zip_links(y)[:limit] if limit else zip_links(y)
        print(f"{y}: {len(links)} zip files")
        for url in links:
            tmp = cache / "current.zip"
            with requests.get(url, headers=UA, stream=True, timeout=600) as r:
                if not r.ok:
                    print(f"  {url}: HTTP {r.status_code}"); continue
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 22):
                        f.write(chunk)
            got = scan_zip(tmp)
            print(f"  {url.rsplit('/', 1)[1]}: {len(got)} matching grants")
            rows += got
            tmp.unlink(missing_ok=True)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--years", nargs="+", type=int, default=[2025, 2024])
    ap.add_argument("--limit", type=int, help="max zip files per year (for a quick test)")
    ap.add_argument("--xml-dir")
    ap.add_argument("--cache", default="raw/irs")
    ap.add_argument("--out", default="data/funders")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.download:
        grants = download_and_scan(a.years, Path(a.cache), a.limit)
    else:
        grants = pd.DataFrame([g for f in Path(a.xml_dir).glob("*.xml") for g in parse_return(f.read_bytes())])
    if grants.empty:
        raise SystemExit("No grants to tracked nonprofits found")
    grants.to_csv(out / "grants.csv", index=False)
    pros, cur, method = rank(grants)
    pros.to_csv(out / "prospects.csv", index=False)
    cur.to_csv(out / "codepath_funders.csv", index=False)
    (out / "method.txt").write_text(method)
    print(f"{len(grants):,} grants from {grants.funder_ein.nunique():,} funders; {len(cur)} to CodePath; "
          f"{len(pros):,} prospects ranked by {method}")


if __name__ == "__main__":
    main()
