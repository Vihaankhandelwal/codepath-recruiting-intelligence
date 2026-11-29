"""
Skills Radar, v0 (Phase 1, "What" layer of the merged platform).

1. Pulls open jobs from public Greenhouse and Lever job-board feeds (published by
   the companies for job aggregators; no login, no scraping of HTML pages).
2. Keeps internship / new-grad / entry-level postings.
3. Tags skills with a curated dictionary (v0; the plan's v1 replaces this with a
   fine-tuned extractor trained on ~300 hand-labeled postings).
4. Scores how much of each role family's in-demand skill set each CodePath
   pathway covers, using only skills CodePath's own courses page names.

Usage:
    python3 skills_radar.py --out data/            # fetches live feeds
    python3 skills_radar.py --cache raw/jobs --out data/   # reuse saved feeds
"""
import argparse
import html
import json
import re
import time
import urllib.request
from collections import Counter
from pathlib import Path

import pandas as pd

GREENHOUSE = ["airbnb", "stripe", "databricks", "figma", "robinhood", "coinbase", "discord", "dropbox",
              "pinterest", "reddit", "lyft", "cloudflare", "asana", "gitlab", "datadog", "twilio", "mongodb",
              "roblox", "instacart", "brex", "duolingo", "affirm", "samsara", "scaleai", "anthropic",
              "squarespace", "toast", "okta", "elastic", "hubspot", "nuro", "waymo", "flexport", "gusto",
              "chime", "verkada", "airtable", "vercel", "wealthfront", "grammarly", "zscaler", "sofi",
              "doordashusa", "appliedintuition", "pure storage".replace(" ", ""), "rubrik", "snowflake",
              "crowdstrike", "intuit", "epicgames",
              # added for geographic coverage of the hub regions (Texas, Southeast, Mid-Atlantic, Midwest, Southwest);
              # boards that don't exist are skipped
              "calendly", "salesloft", "greenlight", "bumble", "redventures", "braze", "addepar", "jumptrading",
              "imc", "tempus", "sproutsocial", "fetchrewards", "axon", "olo", "appian", "cvent", "khoros",
              "q2ebanking", "kasisto", "ncino", "pindrop", "bitsight", "masterclass", "chess"]
LEVER = ["palantir", "spotify", "plaid", "rippling", "attentive", "zoox", "kraken", "ro", "matchgroup", "whoop"]

EARLY = re.compile(r"\b(?:intern(?:ship)?|new grad|new graduate|university grad|graduate|early career|entry[- ]level|"
                   r"apprentice|junior|campus|co-?op)\b", re.I)
TECH = re.compile(r"(?:engineer|developer|software|data|machine learning|\bml\b|\bai\b|security|cyber|analyst|"
                  r"scientist|ios|android|mobile|frontend|front-end|backend|back-end|full[- ]stack|devops|sre)", re.I)

# Skill dictionary: canonical skill -> patterns. Grouped so related spellings count once.
SKILLS = {
    "Python": [r"\bpython\b"], "Java": [r"\bjava\b(?!script)"], "JavaScript": [r"\bjavascript\b", r"\bjs\b"],
    "TypeScript": [r"\btypescript\b"], "C++": [r"c\+\+"], "Go": [r"\bgolang\b", r"\bgo\b(?= |,)(?=.*\b(language|programming)\b)"],
    "Kotlin": [r"\bkotlin\b"], "Swift": [r"\bswift\b"], "SQL": [r"\bsql\b", r"postgres", r"mysql"],
    "HTML/CSS": [r"\bhtml\b", r"\bcss\b"], "React": [r"\breact(\.js|js)?\b"], "Node.js": [r"\bnode(\.js|js)?\b"],
    "REST APIs": [r"\brest(ful)?\b", r"\bapis?\b"], "Git": [r"\bgit\b", r"github", r"version control"],
    "Data structures & algorithms": [r"data structures?", r"algorithms?"],
    "Cloud (AWS/GCP/Azure)": [r"\baws\b", r"\bgcp\b", r"\bazure\b", r"google cloud", r"cloud"],
    "Docker/Kubernetes": [r"docker", r"kubernetes", r"\bk8s\b", r"containers?"],
    "Linux": [r"\blinux\b", r"\bunix\b"],
    "Machine learning": [r"machine learning", r"\bml\b", r"deep learning", r"pytorch", r"tensorflow", r"scikit"],
    # Strict patterns: a bare "AI" is left out because company boilerplate ("we are an AI company") mentions it.
    "LLMs / generative AI": [r"\bllms?\b", r"large language models?", r"generative ai", r"\bgenai\b",
                             r"prompt engineering", r"retrieval[- ]augmented", r"\brag\b", r"ai agents?",
                             r"agentic", r"\bai[- ](powered|native|assisted) (applications?|products?|tools?|features?)"],
    "Testing": [r"unit tests?", r"\btesting\b", r"\bqa\b"],
    # "security" alone is skipped (benefits text says "social security", "security clearance").
    "Security fundamentals": [r"(application|information|network|cloud|product|offensive|defensive) security",
                              r"security engineering", r"vulnerabilit", r"threat (model|intel|detection)",
                              r"incident response", r"\bsiem\b", r"penetration test", r"\bsoc\b analyst"],
    "Networking": [r"\bnetworking\b", r"tcp/ip", r"\bdns\b", r"firewalls?"],
    "iOS": [r"\bios\b"], "Android": [r"\bandroid\b"],
    "Data analysis": [r"data analysis", r"\bpandas\b", r"\btableau\b", r"statistics", r"analytics"],
    "Communication & teamwork": [r"communication", r"collaborat", r"teamwork"],
}
COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in SKILLS.items()}

# What CodePath's courses page says each pathway teaches (pathway level; checked Nov 26, 2026).
PATHWAYS = {
    "Applied AI Engineering": ["LLMs / generative AI", "Python", "Git", "REST APIs"],
    "Technical Interview Prep": ["Data structures & algorithms", "Python"],
    "Cybersecurity": ["Security fundamentals"],
    "Web Development": ["HTML/CSS", "JavaScript", "React", "Node.js", "SQL", "REST APIs"],
    "iOS Development": ["iOS"],
    "Android Development": ["Android"],
}


def role_family(title: str) -> str:
    t = title.lower()
    if re.search(r"security|cyber", t): return "Security"
    if re.search(r"machine learning|\bml\b|\bai\b|data scien|research", t): return "AI / ML / Data science"
    if re.search(r"data (engineer|analyst)|analytics|analyst", t): return "Data / Analytics"
    if re.search(r"\bios\b|android|mobile", t): return "Mobile"
    if re.search(r"front|web|full[- ]?stack", t): return "Web / Full-stack"
    return "Software engineering (general)"


def fetch(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "codepath-skills-radar/0.1 (student project)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def pull(cache: Path, live: bool):
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for co in GREENHOUSE:
        f = cache / f"gh_{co}.json"
        try:
            if live and not f.exists():
                f.write_text(json.dumps(fetch(f"https://boards-api.greenhouse.io/v1/boards/{co}/jobs?content=true")))
                time.sleep(0.3)
            for j in json.loads(f.read_text()).get("jobs", []):
                text = re.sub(r"<[^>]+>", " ", html.unescape(j.get("content") or ""))
                rows.append({"company": co, "source": "greenhouse", "title": j.get("title", ""),
                             "location": (j.get("location") or {}).get("name", ""), "url": j.get("absolute_url", ""),
                             "updated": j.get("updated_at", ""), "text": text})
        except Exception as e:
            print(f"  skip greenhouse/{co}: {type(e).__name__}")
    for co in LEVER:
        f = cache / f"lv_{co}.json"
        try:
            if live and not f.exists():
                f.write_text(json.dumps(fetch(f"https://api.lever.co/v0/postings/{co}?mode=json")))
                time.sleep(0.3)
            for j in json.loads(f.read_text()):
                text = " ".join([j.get("descriptionPlain", "")] + [l.get("content", "") for l in j.get("lists", [])])
                text = re.sub(r"<[^>]+>", " ", html.unescape(text))
                rows.append({"company": co, "source": "lever", "title": j.get("text", ""),
                             "location": (j.get("categories") or {}).get("location", ""), "url": j.get("hostedUrl", ""),
                             "updated": j.get("createdAt", ""), "text": text})
        except Exception as e:
            print(f"  skip lever/{co}: {type(e).__name__}")
    return pd.DataFrame(rows)


def tag(text: str):
    return [k for k, pats in COMPILED.items() if any(p.search(text) for p in pats)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="raw/jobs")
    ap.add_argument("--out", default="data/")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(exist_ok=True, parents=True)

    jobs = pull(Path(a.cache), live=not a.offline)
    print(f"Pulled {len(jobs):,} open jobs from {jobs.company.nunique()} companies")
    early = jobs[jobs.title.str.contains(EARLY) & jobs.title.str.contains(TECH)].copy()
    early = early.drop_duplicates(["company", "title", "location"])
    early["role"] = early.title.map(role_family)
    early["skills"] = (early.title + " " + early.text).map(tag)
    print(f"Early-career tech postings: {len(early):,} at {early.company.nunique()} companies")

    # Skill demand overall and by role family (share of postings mentioning each skill)
    long = early.explode("skills").dropna(subset=["skills"])
    overall = (long.groupby("skills").size() / len(early)).sort_values(ascending=False).rename("share").reset_index()
    by_role = (long.groupby(["role", "skills"]).size()
               .div(early.groupby("role").size(), level="role").rename("share").reset_index())
    roles = early.role.value_counts().rename_axis("role").reset_index(name="postings")

    # Coverage: for each pathway x role family, share of that role's demand (weighted by how often
    # each skill is asked for) that the pathway's stated skills cover. Soft skills excluded.
    cov = []
    for role, g in by_role[by_role.skills != "Communication & teamwork"].groupby("role"):
        top = g.sort_values("share", ascending=False).head(10)
        total = top.share.sum()
        for p, sk in PATHWAYS.items():
            covered = top[top.skills.isin(sk)]
            cov.append({"pathway": p, "role": role, "coverage": round(covered.share.sum() / total, 3) if total else 0,
                        "covered_skills": ", ".join(covered.skills), "top_skills": ", ".join(top.skills)})
    cov = pd.DataFrame(cov)

    early[["company", "source", "title", "location", "role", "url", "updated"]].assign(
        skills=early.skills.map("; ".join)).to_csv(out / "skills_postings.csv", index=False)
    overall.to_csv(out / "skills_overall.csv", index=False)
    by_role.to_csv(out / "skills_by_role.csv", index=False)
    roles.to_csv(out / "skills_roles.csv", index=False)
    cov.to_csv(out / "skills_coverage.csv", index=False)

    print("\nRole families:\n", roles.to_string(index=False))
    print("\nMost-requested skills (share of early-career postings):")
    print(overall.head(15).to_string(index=False, float_format=lambda x: f"{x:.0%}"))
    best = cov.sort_values("coverage", ascending=False).groupby("role").head(1)
    print("\nBest-matching pathway per role:\n", best[["role", "pathway", "coverage", "covered_skills"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
