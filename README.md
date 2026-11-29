# CodePath Recruiting Intelligence

A student consulting project for CodePath (SJSU, Fall 2026). It answers four questions in order, one phase each:

| Phase | Question | Script | Data |
| --- | --- | --- | --- |
| 1–2 | **Where** should CodePath recruit next? | `campus_engine.py` | Public (College Scorecard) |
| 1–2 | **What** do employers want, and what stops students from applying? | `skills_radar.py`, `doubts_and_clips.py` | Public (job boards, CodePath YouTube) |
| 3 | **How** should reminders and messages go out, and how do we test them? | `phase3_nudges.py` | CodePath's application data (demo data until shared) |
| 4 | **Did it work?** What does each outreach channel add? | `phase4_attribution.py` | CodePath's touchpoint and holdout data (demo data until shared) |

`validate.py` checks every CodePath file before Phase 3 or 4 touches it. `tests/` holds 56 automated tests. `run_all.sh` rebuilds every output and runs them.

No names, emails or other personal data are used anywhere. Phase 3 and 4 refuse to run if a file contains them.

---

## Results

### Where to recruit (real data, College Scorecard Nov 2, 2026 release)

- **2,085 colleges scored.** These are public or nonprofit schools with a CS program and 500+ undergrads. **670 are minority-serving.**
- The model learns what CodePath's **11 known partners** have in common, using 7 school traits: size, Pell share, first-generation share, CS share, minority-serving status, public/private and 2-year/4-year. It then scores every other school on how closely it matches. The method is positive-unlabeled learning: the known partners are the positives, and every other school is unlabeled.
- **Opportunity = fit × estimated CS students.** The top 100 targets, a 100-school mission list (minority-serving or 40%+ Pell) and a **HubSpot import file** (149 schools, all with web domains) are in `data/`.
- **Top metro clusters for regional deals:** New Brunswick NJ / NYC (28 schools, 20 minority-serving), Northern Virginia (12), Irvine CA (17, 16 minority-serving), Richardson TX, Berkeley, Boston, Tempe and Chicago.

**How well it works.** Known partners are hidden from training, and the test checks where they land. This is repeated over 20 random splits.

| Ranking method | Where hidden partners land (median percentile) |
| --- | --- |
| Random | 50.0% |
| Fit model (v2) | 94.3% (88.8–98.9% across splits) |
| "Biggest CS program first" | 97.5% |
| Fit × size (what the target list uses) | 97.8%, about the same as size alone |

Partner size explains most of the result, because most known partners are big CS schools. **What the fit score adds shows up at smaller schools.** Each partner was also hidden on its own. Across the 5 smaller partners (Merritt, Johnson C. Smith, Howard, Bowie State and CSU Monterey Bay), the fit score ranks them **12 points higher on average** than size alone does. Johnson C. Smith is the largest case at +24 points. See `data/partner_recovery_by_school.csv`. In practice, ranking by size alone would miss small HBCUs and community colleges that look a lot like CodePath's partners.

**Stability.** The model was refit on 40 resampled versions of the data. **91 of the top 100** schools stay in the top 100 at least 80% of the time; this is the `stable` column. Each school also gets a fit range (`fit_low`–`fit_high`) and a plain-English reason, for example: *"Hispanic-serving (31% Hispanic), ~8,852 CS students, public 2-year, no CodePath partnership yet."*

Two fixes over v1:
- **Small-school noise.** CS share at small schools is noisy, so it is shrunk toward the state average (empirical Bayes).
- **Missing minority-serving flags.** Scorecard's flag is blank for some schools, including FIU and Miami Dade. Enrollment-based eligibility now fills those gaps: 25%+ Hispanic, 40%+ Black, or 20%+ Native.

### What employers want (real data, Nov 26, 2026)

- 261 early-career tech postings from 27 companies. Python appears in 75%, data structures and algorithms in 44%, and LLM/generative-AI skills in 34%.
- `data/skills_coverage.csv` scores how much of each role family's top skills each CodePath pathway covers.

### Student doubts and answer clips

- The 8 doubts that stop students from applying are listed with the evidence for each in `data/doubts.csv`.
- The clip finder searches CodePath's YouTube captions for the one-minute moment that answers each doubt.
  - It scores each window on keyword overlap (TF-IDF) and meaning (MiniLM sentence embeddings, optional).
  - It requires an "answer phrase" (for example "hours a week" for the time doubt).
  - It penalizes filler and centers the excerpt on the answer.
- Each clip is marked "ready to review", "check first" or "no good clip - record one". **A person reviews every clip before anything is cut.**
- The current `clip_candidates.csv` is from the v1 run with v2 labels applied. Rerunning v2 on the real captions needs the caption files downloaded again (see Run it).

### Phase 3: reminders and A/B tests (demo data; ready for CodePath's)

- **Reminder planner.** It finds where each applicant stopped (started → submitted → assessment → admitted → enrolled) and picks today's reminder. Rules:
  - At most one reminder every 2 days and 5 per term.
  - No repeats.
  - Nothing to anyone who unsubscribed or already enrolled.
  - Deadline reminders 7 and 2 days out.
- **Test kit:**
  - Stable 50/50 assignment from a hash of the applicant ID, so a rerun never moves anyone.
  - A sample-size calculator: 1,534 per group to detect +5 points on a 55% step.
  - A readout: lift, 95% CI, p-value, chance the variant beats control, an unsubscribe guardrail, and a plain call (ship / keep control / keep testing / stop).
- **Checked by simulation.** Over 2,000 simulated tests, the false-alarm rate is **4.8%** (target 5%) and power is **82%** (target 80%). The 95% CI covers the true lift 95% of the time (2,000 simulations).

### Phase 4: what each channel adds (demo data with a known answer; ready for CodePath's)

The demo builds 6,000 applicant journeys where each channel's true effect is known. Each method is then scored on how well it recovers that truth:

| Method | Rank match with truth | Average error in channel share |
| --- | --- | --- |
| Markov chain (removal effect) | 0.43 | 6.7 pts |
| Exposure model | **0.94** | **2.5 pts** |
| Last touch (what most dashboards show) | over-credits high-reach channels | |

Markov and last-touch credit go to channels that **reach** many people. In the demo, Instagram gets about twice its true share. They under-credit channels that **change** outcomes, such as Tech Fellows.

- **Recommendation:** use the exposure model and school holdouts for decisions. Keep Markov as a comparison.
- **Holdout test.** Hold out a random half of schools from one channel for a term, stratified by school size, then compare.
  - On demo data with a true lift of 1.2 enrollments per 100 CS students, it estimates **1.32 (90% CI 0.95–1.69)**.
  - Over 200 simulated terms, the 90% CI covers the truth 87% of the time. That is slightly narrow at 60 schools per arm, so treat its edges as rough.
  - When there is no effect, it raises a false alarm 3.5% of the time (target 5%).

---

## Run it

```bash
pip install -r requirements.txt
./run_all.sh                     # rebuild everything and run all tests
```

Step by step:

```bash
# Campus engine: download "Most Recent Institution-Level Data" from https://collegescorecard.ed.gov/data/ into raw/
python3 campus_engine.py --scorecard raw/Most-Recent-Cohorts-Institution.csv --partners data/partners_seed.csv --out data/
python3 campus_engine.py --demo --out data/demo/        # no download needed

# Skills radar (live feeds, saved to raw/jobs; add --offline to reuse them)
python3 skills_radar.py --out data/

# Clip finder: caption files (.en.vtt) in raw/clips, e.g.
#   yt-dlp --skip-download --write-auto-subs --sub-langs en -o "raw/clips/%(id)s" <video url>
python3 doubts_and_clips.py --vtt raw/clips --out data/ [--embed-model path/to/all-MiniLM-L6-v2-onnx]

# Phase 3 on CodePath data
python3 validate.py applicants applicants.csv           # check a file before sharing it
python3 phase3_nudges.py --applicants applicants.csv --sent reminders_sent.csv --today 2027-01-12 --deadline 2027-02-01
python3 phase3_nudges.py --size --base 0.55 --lift 0.05
python3 phase3_nudges.py --analyze test_results.csv

# Phase 4 on CodePath data
python3 phase4_attribution.py --touchpoints touchpoints.csv
python3 phase4_attribution.py --holdout holdout_results.csv
```

## What CodePath would share

`templates/` has one example file per input, and `templates/README.md` lists every column. All inputs use **hashed applicant IDs only**. `validate.py` checks each file and stops with a list of every problem if:
- a required column is missing
- a column is named like personal data (email, name, phone, address, birth date)
- any value looks like an email or phone number
- dates are unreadable, in the future or out of funnel order
- IDs are duplicated
- counts are impossible (converted > sent)
- a control group or holdout arm is missing

Nothing is written when a check fails.

## Testing

`python3 -m pytest -q tests/` runs 56 tests in about a minute:

| Area | What is checked |
| --- | --- |
| Campus engine | Recovers hidden partners on synthetic data. Shrinkage pulls small schools more. Runs with missing columns. Same input gives the same output. Score ranges are consistent. Partners are never listed as targets. Clean HubSpot domains. Cluster rules. On real data: all 11 partners matched, FIU and Miami Dade flagged minority-serving, no gaps in scores, beats random and helps small partners, output files agree with each other. |
| Clip finder | Caption parsing. The right window for every doubt on a test transcript. A clear message when no captions are found. |
| Phase 3 | Assignment is stable, balanced and independent across tests. Sample sizes match the standard formula. False-alarm rate and power by simulation. CI coverage. Every readout call. Zero and 100% conversion. Each reminder rule. Unsubscribes. The 2-day gap, no repeats and the 5-per-term cap over 14 simulated days. |
| Phase 4 | Markov result matches a hand calculation. No crash with zero enrollments. Paths follow time order. Exposure model recovers known effects. Holdout split is balanced in every size group. Holdout CI coverage and false-alarm rate by simulation. p-value never reported as 0. |
| Input checks | All templates pass. Personal-data columns and hidden emails are refused. Funnel order, bad dates, future dates, duplicates, empty files, bad 0/1 values, test results with no control or impossible counts, touchpoint consistency, holdout arms. |
| Command line | Every script runs end to end on demo data and on the templates. Bad files stop with a readable message and write nothing. Missing arguments explain themselves. |
| Skills radar | Known false positives avoided ("JavaScript" isn't Java, "social security" isn't a security skill). Role families. A full offline run from saved feeds. |

The real-data campus tests run when the Scorecard file is in `raw/` (or `SCORECARD=path`); otherwise they are skipped.

## Limits

- **Only 12 CodePath partners are public** (11 match a school in the data). The model is trained on those. CodePath's full partner list would make it much stronger, and the same scripts would take it as-is (`--partners`).
- **Phase 3 and 4 results above come from demo data.** They show the tools work and recover known answers. They say nothing about CodePath's real funnel or channels until CodePath's data is run through them.
- **The exposure model is only unbiased when exposure isn't driven by intent.** A student who searches for CodePath was already interested. Holdouts are the causal answer; the exposure model is the best non-experimental cross-check.
- **Skills are tagged with a curated dictionary**, tested against known false positives. A trained extractor would catch more phrasing.
- **The clip finder ranks candidates; it does not decide.** Every clip needs a person to watch it before use.
