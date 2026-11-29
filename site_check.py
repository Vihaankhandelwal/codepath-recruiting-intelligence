"""
Website checker: automated tests for codepath.org's apply path, run weekly by GitHub Actions.

It turns the team's Week 8 manual website review into checks that run every week, so a regression (a dead Apply
button, a stale term, two different salary numbers) is caught the week it appears instead of at the next audit.

Checks, on the pages a prospective student reads before applying:
  dead_apply_link   an Apply / Join / Enroll button whose link is empty, "#", or javascript:
  broken_link       a link to codepath.org (or its apply portal) that returns HTTP 400 or higher
  stale_term        a term that has ended, or has started while the page already advertises a later one
                    ("enrolled in Fall 2026" next to Spring 2027 applications); news/blog pages are skipped
  number_mismatch   the same claim with different numbers on different pages: salary premium over peers,
                    students served, hiring companies
  internal_label    internal wording shown to students ("OneApp Funnel", "configured per cohort") or the brand
                    misspelled as "Codepath"

Usage: python3 site_check.py --out data/monitors        (live)
       python3 site_check.py --html-dir fixtures/ ...   (offline: one saved HTML file per page)
Output: site_check.json (this run's issues) and site_check_history.csv (one row per run, for the trend chart).
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
from bs4 import BeautifulSoup

PAGES = {
    "Home": "https://www.codepath.org/",
    "Courses": "https://www.codepath.org/courses",
    "Courses FAQ": "https://www.codepath.org/courses-faq",
    "Applied AI Engineering": "https://www.codepath.org/courses/applied-ai-engineering",
    "Technical Interview Prep": "https://www.codepath.org/courses/tech-interview-prep",
    "Cybersecurity": "https://www.codepath.org/courses/cybersecurity",
    "Web Development": "https://www.codepath.org/courses/web-development",
    "Events": "https://www.codepath.org/events",
    "Impact": "https://www.codepath.org/impact",
    "About": "https://www.codepath.org/about",
    "Higher Ed": "https://www.codepath.org/higher-ed",
}
APPLY = re.compile(r"\b(apply|join|enroll|sign up|get started)\b", re.I)
JARGON = [(re.compile(r"oneapp\s+funnel", re.I), "internal application name shown to students"),
          (re.compile(r"configured per cohort", re.I), "internal wording in student-facing copy"),
          (re.compile(r"\bCodepath\b"), 'brand spelled "Codepath"')]
CLAIMS = {
    "salary premium over peers": re.compile(r"\$\s?(\d{2})\s?K\s+(?:more|premium|higher|above)", re.I),
    "students served": re.compile(r"(\d{2},\d{3})\+?\s+(?:students|learners|alumni)", re.I),
    "hiring companies": re.compile(r"(\d,\d{3})\+?\s+(?:companies|employers)", re.I),
}
TERM = re.compile(r"\b(Spring|Summer|Fall)\s+(20\d\d)\b")
TERM_END = {"Spring": (5, 31), "Summer": (8, 15), "Fall": (12, 20)}
TERM_START = {"Spring": (1, 15), "Summer": (6, 1), "Fall": (8, 20)}
ORDER = {"Spring": 0, "Summer": 1, "Fall": 2}
UA = {"User-Agent": "codepath-recruiting-intelligence site check (github.com/Vihaankhandelwal)"}


def term_is_past(season: str, year: int, today: dt.date) -> bool:
    m, d = TERM_END[season]
    return dt.date(year, m, d) < today


def term_is_stale(season: str, year: int, today: dt.date, latest: tuple) -> bool:
    """Ended, or already started while the same page names a later term (the cycle has moved on)."""
    if term_is_past(season, year, today):
        return True
    m, d = TERM_START[season]
    return dt.date(year, m, d) <= today and (year, ORDER[season]) < latest


def page_issues(name: str, url: str, html: str, today: dt.date) -> tuple[list, dict, set]:
    """Issues found on one page, the claims it makes, and the codepath links it contains."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    issues, links = [], set()
    for a in soup.find_all("a"):
        label = re.sub(r"\s+", " ", a.get_text(" ")).strip()
        href = (a.get("href") or "").strip()
        question = label.endswith("?") or re.match(r"(who|what|how|when|where|why|can|do|does|is|are)\b", label, re.I)
        if label and APPLY.search(label) and not question and len(label) < 60 and (href in ("", "#") or href.lower().startswith("javascript")):
            issues.append({"severity": "high", "check": "dead_apply_link", "page": name, "url": url,
                           "detail": f'"{label}" button has no link (href="{href}")'})
        full = urljoin(url, href)
        host = urlparse(full).netloc
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript")) and host.endswith("codepath.org"):
            links.add(full.split("#")[0])
    if "/news" not in url and "/blog" not in url:
        seen, terms = set(), TERM.findall(text)
        latest = max(((int(y), ORDER[s]) for s, y in terms), default=(0, 0))
        for season, year in terms:
            if (season, year) not in seen and term_is_stale(season, int(year), today, latest):
                seen.add((season, year))
                why = "a term that has already ended" if term_is_past(season, int(year), today) else "while the page is already on a later term"
                issues.append({"severity": "medium", "check": "stale_term", "page": name, "url": url,
                               "detail": f'mentions "{season} {year}", {why}'})
    for rx, why in JARGON:
        m = rx.search(text)
        if m:
            issues.append({"severity": "low", "check": "internal_label", "page": name, "url": url, "detail": f'"{m.group(0)}": {why}'})
    claims = {k: sorted(set(rx.findall(text))) for k, rx in CLAIMS.items()}
    return issues, {k: v for k, v in claims.items() if v}, links


def mismatches(claims_by_page: dict) -> list:
    out = []
    for claim in CLAIMS:
        vals = {p: c[claim] for p, c in claims_by_page.items() if claim in c}
        distinct = sorted({v for vs in vals.values() for v in vs})
        if len(distinct) > 1:
            show = (lambda x: f"${x}K") if claim.startswith("salary") else (lambda x: x)
            where = "; ".join(f"{p}: {', '.join(map(show, v))}" for p, v in vals.items())
            out.append({"severity": "medium", "check": "number_mismatch", "page": "several", "url": "",
                        "detail": f"{claim} differs across pages ({where})"})
    return out


def run(fetch, today: dt.date, check_links=True, max_links=150):
    issues, claims, links, status = [], {}, set(), {}
    for name, url in PAGES.items():
        code, html = fetch(url)
        status[name] = code
        if code >= 400 or not html:
            issues.append({"severity": "high", "check": "broken_link", "page": name, "url": url, "detail": f"page returned HTTP {code}"})
            continue
        i, c, l = page_issues(name, url, html, today)
        issues += i; links |= l
        if c:
            claims[name] = c
    issues += mismatches(claims)
    if check_links:
        for link in sorted(links - set(PAGES.values()))[:max_links]:
            code, _ = fetch(link, head=True)
            if code >= 400:
                issues.append({"severity": "high", "check": "broken_link", "page": "linked page", "url": link, "detail": f"HTTP {code}"})
    return issues, status


def live_fetch():
    import requests
    s = requests.Session(); s.headers.update(UA)

    def fetch(url, head=False):
        try:
            r = s.head(url, allow_redirects=True, timeout=20) if head else s.get(url, timeout=30)
            if head and r.status_code in (403, 405):  # some servers refuse HEAD
                r = s.get(url, timeout=30)
            return r.status_code, ("" if head else r.text)
        except Exception:
            return 599, ""
    return fetch


def dir_fetch(folder: Path):
    """Offline mode: <folder>/<Page name>.html for each page; links are treated as working."""
    def fetch(url, head=False):
        if head:
            return 200, ""
        name = next((n for n, u in PAGES.items() if u == url), None)
        f = folder / f"{name}.html"
        return (200, f.read_text()) if name and f.exists() else (404, "")
    return fetch


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--out", default="data/monitors")
    ap.add_argument("--html-dir")
    ap.add_argument("--no-links", action="store_true")
    a = ap.parse_args()
    today = dt.date.today()
    fetch = dir_fetch(Path(a.html_dir)) if a.html_dir else live_fetch()
    issues, status = run(fetch, today, check_links=not a.no_links)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "site_check.json").write_text(json.dumps({"checked": today.isoformat(), "pages": status, "issues": issues}, indent=1))
    counts = pd.Series([i["check"] for i in issues]).value_counts().to_dict()
    row = {"date": today.isoformat(), "pages_ok": sum(c < 400 for c in status.values()), "issues": len(issues),
           **{k: counts.get(k, 0) for k in ("dead_apply_link", "broken_link", "stale_term", "number_mismatch", "internal_label")}}
    hist = out / "site_check_history.csv"
    h = pd.read_csv(hist) if hist.exists() else pd.DataFrame()
    h = pd.concat([h[h.date != row["date"]] if len(h) else h, pd.DataFrame([row])]).sort_values("date")
    h.to_csv(hist, index=False)
    print(f"{len(issues)} issue(s) on {row['pages_ok']} of {len(PAGES)} pages: {counts}")


if __name__ == "__main__":
    main()
