"""
Doubts table + Clip Finder, v0 ("What" layer: projects 2 and 3 of the merged platform).

Doubts table: the questions that stop students from applying, each with the evidence
behind it (our Fall 2026 survey, n=1,316, and the AI-answer audit) and the asset that
answers it (new page, email, or clip).

Clip finder: reads YouTube auto-captions (.vtt) of CodePath's own videos, cuts them into
60-second windows (30 s stride), and ranks windows against each doubt with TF-IDF cosine
similarity. Output = timestamped candidate clips a person reviews before anything is cut.
v1 swaps TF-IDF for sentence embeddings + a cross-encoder reranker, per the plan.

Usage: python3 doubts_and_clips.py --vtt raw/clips --out data/
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOUBTS = [
    # id, doubt, evidence, answered by, search phrases for the clip finder
    ("time", "Do I have time for this?", "51% name time as their top barrier; 42% can give 5 hours a week or less",
     "Email #2 course-fit table (weekly hours per course); course pages' answer block",
     "how many hours a week time commitment schedule balance classes work part time manage time"),
    ("get_in", "Will I get in?", "32% weren't sure they would get in",
     "New page: Can non-CS majors take CodePath courses?; Email #2",
     "get accepted application assessment eligible requirements prerequisites beginner no experience apply"),
    ("free", "Is it really free?", "33% weren't sure CodePath is free; only 46% knew it is not a paid bootcamp",
     "New page: Is CodePath legit?; course pages' answer block",
     "free no cost totally free tuition bootcamp nonprofit students courses"),
    ("what", "What is CodePath?", "44% have no clear idea what CodePath is",
     "Is CodePath legit? page; homepage answer block",
     "what is codepath nonprofit courses colleges students program mission"),
    ("jobs", "Will it help me get an internship or job?", "70% rank landing an internship first or second",
     "Skills Radar proof points on course pages; legit page outcome facts",
     "internship job offer hired recruiter landed career interview offer full time return offer"),
    ("non_cs", "Can non-CS majors take it?", "Cyber page says 'no-cost to CS students' though CYB101 is open to all majors",
     "New page: Can non-CS majors take CodePath courses?", "major not computer science background different major switched career beginner"),
    ("ai_course", "Is there a free AI engineering course?", "CodePath named on 0 of 5 AI platforms for this search",
     "New page: free AI engineering course", "ai engineering course class agent build ai application free no cost apply students"),
    ("cyber_course", "Is there a free cybersecurity course?", "CodePath named on 0 of 5 AI platforms for this search",
     "New page: free cybersecurity course", "cybersecurity security threat intelligence soc analyst incident blue team"),
]

TITLES = {
    "7ALz4qA8958": "CodePath Alumni Success Panel", "9zbp746dUZM": "EES2024 Google: From CodePath to Three Top Internships (AMA)",
    "KypqNmnpYcE": "EES 2025: I Landed Internships at Top Tech Companies (AMA)",
    "NBYmqXAnAiI": "EES 2025 Verizon: I'm a Cybersecurity Expert (AMA)", "_o4M809OPug": "CodePath: Build Your First AI Agent",
    "zjKmLoIZcBE": "EES2024 Verizon: Cybersecurity Threat Intelligence Pro (AMA)",
    "v5rVW3VnVEM": "Claude Corps Cohort 3 Info Session Recap", "bAP6iAUIP50": "EES 2025 Alumni Takeover! Success Panel",
    "0NE11sxYUTU": "CodePath Student Stories", "o9ElAXXyLtQ": "FIU x CodePath",
}

# Anchor phrases: a window must say at least one of these to count as answering the doubt.
ANCHORS = {
    "time": [r"hours? (a|per) week", r"time commitment", r"\bpart[- ]time\b", r"how much time"],
    "get_in": [r"pre-?work", r"\baccepted\b", r"\bapply\b", r"application", r"no experience"],
    "free": [r"\bfree\b", r"no cost", r"no-cost", r"don't have to pay", r"\btuition\b"],
    "what": [r"codepath (is|was|does|offers|helps)", r"codepath'?s? (courses|mission|program)"],
    "jobs": [r"internships?", r"\boffer\b", r"\bhired\b", r"return offer"],
    "non_cs": [r"\bmajor\b", r"background", r"self-taught", r"career (change|switch)"],
    "ai_course": [r"\bfree\b", r"no cost"],   # the AI course doubt is about it being free; query adds AI terms
    "cyber_course": [r"cyber ?security", r"threat", r"\bsoc\b", r"security analyst"],
}
WEAK = 0.12   # below this, the candidate is flagged for a person to check first

TS = re.compile(r"(\d+):(\d{2}):(\d{2})\.\d{3} -->")


def parse_vtt(path: Path):
    """Return [(start_seconds, text)] with rolling-caption duplicates removed."""
    cues, cur, seen = [], None, set()
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = TS.match(line)
        if m:
            h, mnt, s = map(int, m.groups()); cur = h * 3600 + mnt * 60 + s; continue
        if cur is None or not line.strip() or "-->" in line:
            continue
        txt = re.sub(r"<[^>]+>", "", line).strip()
        if txt and txt not in seen:
            seen.add(txt); cues.append((cur, txt))
    return cues


def windows(cues, size=60, stride=30):
    if not cues:
        return []
    end = cues[-1][0]
    out = []
    for start in range(0, int(end) + 1, stride):
        txt = " ".join(t for s, t in cues if start <= s < start + size)
        if len(txt.split()) >= 40:
            out.append((start, start + size, txt))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vtt", default="raw/clips")
    ap.add_argument("--out", default="data/")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(exist_ok=True, parents=True)

    doubts = pd.DataFrame(DOUBTS, columns=["id", "doubt", "evidence", "answered_by", "query"])
    doubts.drop(columns="query").to_csv(out / "doubts.csv", index=False)

    rows = []
    for f in sorted(Path(a.vtt).glob("*.en.vtt")):
        vid = f.name.split(".")[0]
        for s, e, txt in windows(parse_vtt(f)):
            rows.append({"video": vid, "start": s, "end": e, "text": txt})
    win = pd.DataFrame(rows)
    print(f"{win.video.nunique()} videos, {len(win):,} transcript windows")

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    W = vec.fit_transform(win.text)
    Q = vec.transform(doubts["doubt"] + " " + doubts["query"])
    sim = cosine_similarity(Q, W)

    picks = []
    for i, d in doubts.iterrows():
        anchors = [re.compile(p, re.I) for p in ANCHORS[d.id]]
        has = np.array([any(p.search(t) for p in anchors) for t in win.text])
        order = np.lexsort((-sim[i], ~has))   # windows with an anchor phrase first, then by similarity
        chosen = []
        for j in order:
            r = win.iloc[j]
            # no overlapping windows from the same video
            if any(c.video == r.video and abs(c.start - r.start) < 60 for c in chosen):
                continue
            chosen.append(r)
            if len(chosen) == 3:
                break
        for rank, r in enumerate(chosen, 1):
            sc = round(float(sim[i][r.name]), 3)
            picks.append({"doubt_id": d.id, "doubt": d.doubt, "rank": rank, "score": sc,
                          "status": "strong" if sc >= WEAK else "weak - check first",
                          "video": TITLES.get(r.video, r.video), "start": f"{r.start // 60}:{r.start % 60:02d}",
                          "link": f"https://youtu.be/{r.video}?t={r.start}",
                          "excerpt": " ".join(r.text.split()[:45]) + " ..."})
    picks = pd.DataFrame(picks)
    picks.to_csv(out / "clip_candidates.csv", index=False)
    for d, g in picks[picks["rank"] == 1].groupby("doubt", sort=False):
        r = g.iloc[0]
        print(f"\n[{d}] {r.status} ({r.score}) | {r.video} @ {r.start}\n   {r.excerpt[:220]}")


if __name__ == "__main__":
    main()
