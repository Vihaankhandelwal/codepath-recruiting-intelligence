"""
Doubts table + Clip Finder, v0 ("What" layer: projects 2 and 3 of the merged platform).

Doubts table: the questions that stop students from applying, each with the evidence
behind it (our Fall 2026 survey, n=1,316, and the AI-answer audit) and the asset that
answers it (new page, email, or clip).

Clip finder v2: reads YouTube auto-captions (.vtt) of CodePath's own videos, cuts them into
60-second windows (30 s stride) and ranks windows against each doubt.

v2 scoring (Phase 2):
  * Hybrid relevance = 0.5 x BM25-style TF-IDF + 0.5 x sentence-embedding similarity when an
    ONNX MiniLM model folder is given (--embed-model); TF-IDF only otherwise.
  * A window must contain an "answer phrase" for the doubt (e.g. "hours a week" for the time
    doubt) to be marked ready; host logistics ("drop it in the chat", "next question") are penalized.
  * The excerpt is centered on the answer phrase, so the reviewer sees why it was picked.
  * Status: "ready to review" (answer phrase + good score), "check first", or "no good clip -
    record one" when no window says an answer phrase at all.
A person still watches every clip before anything is cut or posted.

Usage: python3 doubts_and_clips.py --vtt raw/clips --out data/ [--embed-model models/all-MiniLM-L6-v2]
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

# Videos about other programs: they can mention "apply" or "free" without being about CodePath courses.
EXCLUDE = {"v5rVW3VnVEM": "Claude Corps fellowship info session, not about CodePath courses"}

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
READY = 0.35   # hybrid score (0-1, rescaled per doubt) needed for "ready to review"
FILLER = re.compile(r"(drop (it|that|this) in the chat|next question|let's see|q ?& ?a|we have about \d+ minutes|"
                    r"thank you so much|welcome everyone|can you hear|i'll take (maybe )?one more)", re.I)


def embed(texts, model_dir):
    """Mean-pooled MiniLM sentence embeddings via ONNX Runtime (no PyTorch needed).
    model_dir holds model.onnx and tokenizer.json from sentence-transformers/all-MiniLM-L6-v2."""
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(Path(model_dir) / "tokenizer.json"))
    tok.enable_truncation(256); tok.enable_padding()
    sess = ort.InferenceSession(str(Path(model_dir) / "model.onnx"))
    names = {i.name for i in sess.get_inputs()}
    vecs = []
    for i in range(0, len(texts), 64):
        enc = tok.encode_batch(list(texts[i:i + 64]))
        ids = np.array([e.ids for e in enc]); mask = np.array([e.attention_mask for e in enc])
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feed["token_type_ids"] = np.zeros_like(ids)
        h = sess.run(None, feed)[0]
        v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        vecs.append(v / np.linalg.norm(v, axis=1, keepdims=True))
    return np.vstack(vecs)


def excerpt_around(text, anchors, n=45):
    words = text.split()
    for p in anchors:
        m = p.search(text)
        if m:
            k = len(text[:m.start()].split())
            lo = max(0, k - n // 3)
            return ("... " if lo else "") + " ".join(words[lo:lo + n]) + " ..."
    return " ".join(words[:n]) + " ..."


def rescale(x):
    lo, hi = np.percentile(x, 5), x.max()
    return np.clip((x - lo) / (hi - lo + 1e-9), 0, 1)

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
    ap.add_argument("--embed-model", help="folder with model.onnx + tokenizer.json (all-MiniLM-L6-v2)")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(exist_ok=True, parents=True)

    doubts = pd.DataFrame(DOUBTS, columns=["id", "doubt", "evidence", "answered_by", "query"])
    doubts.drop(columns="query").to_csv(out / "doubts.csv", index=False)

    rows = []
    for f in sorted(Path(a.vtt).glob("*.en.vtt")):
        vid = f.name.split(".")[0]
        if vid in EXCLUDE:
            print(f"  skipping {vid}: {EXCLUDE[vid]}")
            continue
        for s, e, txt in windows(parse_vtt(f)):
            rows.append({"video": vid, "start": s, "end": e, "text": txt})
    win = pd.DataFrame(rows, columns=["video", "start", "end", "text"])
    if win.empty:
        raise SystemExit(f"No caption windows found in {a.vtt} (expected *.en.vtt files). Download captions first, "
                         "e.g. yt-dlp --skip-download --write-auto-subs --sub-langs en <video url>")
    print(f"{win.video.nunique()} videos, {len(win):,} transcript windows")

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    W = vec.fit_transform(win.text)
    Q = vec.transform(doubts["doubt"] + " " + doubts["query"])
    sim = cosine_similarity(Q, W)
    if a.embed_model:
        E = embed(list(win.text), a.embed_model)
        qe = embed(list(doubts["doubt"] + " " + doubts["query"]), a.embed_model)
        sim = np.vstack([0.5 * rescale(sim[i]) + 0.5 * rescale(qe[i] @ E.T) for i in range(len(doubts))])
        print("Scoring: hybrid TF-IDF + MiniLM embeddings")
    else:
        sim = np.vstack([rescale(r) for r in sim])
        print("Scoring: TF-IDF (pass --embed-model for the hybrid)")
    filler = np.array([len(FILLER.findall(t)) for t in win.text])
    sim = sim - 0.08 * np.minimum(filler, 3)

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
            anchored = bool(has[r.name])
            status = ("ready to review" if anchored and sc >= READY else
                      "check first" if anchored else "no good clip - record one")
            picks.append({"doubt_id": d.id, "doubt": d.doubt, "rank": rank, "score": sc, "status": status,
                          "video": TITLES.get(r.video, r.video), "start": f"{r.start // 60}:{r.start % 60:02d}",
                          "link": f"https://youtu.be/{r.video}?t={r.start}",
                          "excerpt": excerpt_around(r.text, anchors)})
    picks = pd.DataFrame(picks)
    picks.to_csv(out / "clip_candidates.csv", index=False)
    for d, g in picks[picks["rank"] == 1].groupby("doubt", sort=False):
        r = g.iloc[0]
        print(f"\n[{d}] {r.status} ({r.score}) | {r.video} @ {r.start}\n   {r.excerpt[:220]}")


if __name__ == "__main__":
    main()
