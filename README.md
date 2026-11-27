# CodePath Recruiting Intelligence (Phase 1)

A student consulting project (SJSU, Fall 2026). It combines seven separate project ideas into one platform that answers four questions in order:

1. **Where** to recruit: which colleges to partner with next (`campus_engine.py`)
2. **What** to say: what employers want, and which student doubts to answer (`skills_radar.py`, `doubts_and_clips.py`)
3. **How** to deliver it: website messages and reminders (Phase 3, needs CodePath data)
4. **Did it work**: what each outreach channel adds (Phase 4, needs CodePath data)

Phase 1 uses public data only.

## What's here

| File | What it does |
| --- | --- |
| `campus_engine.py` | Scores every U.S. public or nonprofit college with a CS program (College Scorecard) on how much it looks like CodePath's current partners (positive-unlabeled learning). It then ranks schools by opportunity = fit × CS students. It also writes a "mission list" of schools that are minority-serving or where 40%+ of students get Pell grants, plus state clusters. |
| `skills_radar.py` | Pulls open jobs from the public Greenhouse and Lever job-board feeds and keeps internship and new-grad tech roles. It tags the skills each posting asks for and scores how much of each role's demand each CodePath pathway covers. |
| `doubts_and_clips.py` | Lists the doubts that stop students from applying, with the survey or audit evidence for each. It then searches CodePath's YouTube captions for the one-minute moment that best answers each doubt. A person reviews every clip before anything is cut. |
| `data/` | Outputs from the Nov 26, 2026 run |
| `dashboard_data/` | The files behind the project dashboard |

## Results from the first run (Nov 26, 2026)

- **Campus model:** 2,085 schools scored. The fit model is trained on 11 known partners, and its rankings are checked by hiding some of them from training. The hidden partners land at a median of the 98th percentile. Top states for a regional deal are TX, CA, NY and FL.
- **Skills Radar:** 261 early-career postings from 27 companies. Python appears in 75%, data structures and algorithms in 44%, and LLM/generative-AI skills in 34%.
- **Clip finder:** 6 CodePath videos split into 683 one-minute windows. For example, it found the moment in "Build Your First AI Agent" that says the courses are "no cost, totally free if you're a student in the US."

## Run it

```bash
pip install -r requirements.txt
# 1. Campus engine: download "Most Recent Institution-Level Data" from https://collegescorecard.ed.gov/data/ into raw/
python3 campus_engine.py --scorecard raw/Most-Recent-Cohorts-Institution.csv --partners data/partners_seed.csv --out data/
python3 campus_engine.py --demo          # synthetic data, no download
# 2. Skills radar (saves raw feeds in raw/jobs)
python3 skills_radar.py --out data/
# 3. Clips: put CodePath caption files (.en.vtt) in raw/clips, e.g. with yt-dlp --skip-download --write-auto-subs
python3 doubts_and_clips.py --vtt raw/clips --out data/
```

## Limits

- Only 12 CodePath partners are public (11 match a school in the data). CodePath reports 50+ partners, and its full list would make the fit model much stronger.
- Skills are tagged with a dictionary. The next version trains a model on about 300 hand-labeled postings.
- Clip matching uses TF-IDF. The next version uses sentence embeddings plus a reranker. Weak matches are flagged "check first."
- No student names or personal data are used anywhere.
