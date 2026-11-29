# CodePath Recruiting Intelligence

A student consulting project for CodePath (SJSU, Fall 2026). It answers four questions in order, one phase each:

| Phase | Question | Script | Data |
| --- | --- | --- | --- |
| 1–2 | **Where** should CodePath recruit next? | `campus_engine.py` | Public (College Scorecard) |
| 1–2 | **What** do employers want, and what stops students from applying? | `skills_radar.py`, `doubts_and_clips.py` | Public (job boards, CodePath YouTube) |
| 3 | **How** should reminders and messages go out, and how do we test them? | `phase3_nudges.py` | CodePath's application data (demo data until shared) |
| 4 | **Did it work?** What does each outreach channel add? | `phase4_attribution.py` | CodePath's touchpoint and holdout data (demo data until shared) |

`validate.py` checks every CodePath file before Phase 3 or 4 touches it. `tests/` holds 62 automated tests. `run_all.sh` rebuilds every output and runs them.

No names, emails or other personal data are used anywhere. Phase 3 and 4 refuse to run if a file contains them.

---

## Results

### Where to recruit (real data, College Scorecard Nov 2, 2026 release)

- **2,085 colleges scored.** These are public or nonprofit schools with a CS program and 500+ undergrads. **670 are minority-serving.**
- The model learns what CodePath's **14 known partners** have in common (found in public sources; `data/partners_seed.csv` lists the source for each), using 7 school traits: size, Pell share, first-generation share, CS share, minority-serving status, public/private and 2-year/4-year. It then scores every other school on how closely it matches. The method is positive-unlabeled learning: the known partners are the positives, and every other school is unlabeled.
- **Opportunity = fit × estimated CS students.** The top 100 targets, a 100-school mission list (minority-serving or 40%+ Pell) and a **HubSpot import file** (147 schools, all with web domains) are in `data/`.
- **Top metro clusters for regional deals:** New Brunswick NJ / NYC (30 schools, 21 minority-serving), Northern Virginia (11), Irvine CA (17, 16 minority-serving), Richardson TX, Berkeley, Boston, Tempe and Chicago.

**How well it works.** Known partners are hidden from training, and the test checks where they land. This is repeated over 20 random splits.

| Ranking method | Where hidden partners land (median percentile) |
| --- | --- |
| Random | 50.0% |
| Fit model (v2) | 95.3% (91.2–97.9% across splits) |
| "Biggest CS program first" | 93.5% |
| Fit × size (what the target list uses) | 94.6% |

With the first 11 partners, size alone did slightly better than the fit model (97.5% vs 94.3%). Adding the 3 partners we found later (all smaller schools) flipped that: the fit model now beats size alone. **What the fit score adds shows up at smaller schools.** Each partner was also hidden on its own. Across the 7 smaller partners, the fit score ranks them **20 points higher on average** than size alone does (`data/partner_recovery_by_school.csv`).

**Blind test.** The first model was built on 11 partners before we found Florida Memorial, Florida Atlantic and Delaware State. Retrained on the original 11 only, it had already rated them at fit **86, 98 and 91** out of 100. Size alone would have put Florida Memorial and Delaware State near the middle of the list (51st and 56th percentile). This is the cleanest test we have: the model recognized partner schools it had never been told about (`blind_test.py`, `data/new_partner_blind_test.csv`).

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
- **Rerun on Nov 29, 2026** with v2 and embeddings on the YouTube transcripts of 9 CodePath videos. One video, a Claude Corps fellowship info session, is excluded because it is about a different program. That leaves 811 one-minute windows.
- **First-pass review** (`data/clip_review.csv`, by us; CodePath should confirm):
  - 4 doubts have a good clip: "Will I get in?", "Is it really free?", "What is CodePath?" and "Is there a free AI course?"
  - 1 is usable with a caption: "Do I have time?"
  - 3 need a short new recording: jobs, non-CS majors and the free cybersecurity course. For those, CodePath's videos never answer the question directly.

### Phase 3: reminders and A/B tests (ready to run; numbers below are from demo data)

- **Ready-to-send emails.** `templates/reminder_emails.md` has one email per reminder rule, plus a test variant for "finish your application" that answers the top doubt (time). The planner attaches the right subject line to each reminder.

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

### Phase 4: what each channel adds (ready to run; numbers below are from demo data)

- **Real holdout plan.** `data/phase4/holdout_plan.csv` splits the top 100 target schools 50/50 into "treat" (new outreach) and "holdout" (business as usual for one term). The split is stratified by CS size and minority-serving status, and the fixed seed lets it be published before the term starts.
- **Power table.** `data/phase4/holdout_power.csv` shows the chance of detecting a lift (1.0 extra enrollment per 100 CS students) at different scales. With 50 schools per arm, it is 93% if schools vary by 1.5 and 70% if they vary by 2.0. CodePath's first term of data shows which row applies.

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
python3 phase4_attribution.py --plan-holdout data/top_targets.csv --n-schools 100   # real holdout plan + power table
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

`python3 -m pytest -q tests/` runs 62 tests in about a minute:

| Area | What is checked |
| --- | --- |
| Campus engine | Recovers hidden partners on synthetic data. Shrinkage pulls small schools more. Runs with missing columns. Same input gives the same output. Score ranges are consistent. Partners are never listed as targets. Clean HubSpot domains. Cluster rules. On real data: all 14 partners matched, the blind test on later-found partners, FIU and Miami Dade flagged minority-serving, no gaps in scores, beats random and helps small partners, output files agree with each other. |
| Clip finder | Caption parsing. The right window for every doubt on a test transcript. A clear message when no captions are found. Off-topic videos are skipped. The review file covers every doubt. |
| Phase 3 | Assignment is stable, balanced and independent across tests. Sample sizes match the standard formula. False-alarm rate and power by simulation. CI coverage. Every readout call. Zero and 100% conversion. Each reminder rule. Unsubscribes. The 2-day gap, no repeats and the 5-per-term cap over 14 simulated days. Every rule has an email, and the test variant goes only where one exists. |
| Phase 4 | Markov result matches a hand calculation. No crash with zero enrollments. The real holdout plan is balanced in every stratum and reproducible. Power grows with schools. Paths follow time order. Exposure model recovers known effects. Holdout split is balanced in every size group. Holdout CI coverage and false-alarm rate by simulation. p-value never reported as 0. |
| Input checks | All templates pass. Personal-data columns and hidden emails are refused. Funnel order, bad dates, future dates, duplicates, empty files, bad 0/1 values, test results with no control or impossible counts, touchpoint consistency, holdout arms. |
| Command line | Every script runs end to end on demo data and on the templates. Bad files stop with a readable message and write nothing. Missing arguments explain themselves. |
| Skills radar | Known false positives avoided ("JavaScript" isn't Java, "social security" isn't a security skill). Role families. A full offline run from saved feeds. |

The real-data campus tests run when the Scorecard file is in `raw/` (or `SCORECARD=path`); otherwise they are skipped.

## Limits

- **Only 15 current CodePath partners are public** (14 match a school in the data). CodePath reports 50+ for-credit partners. Three more schools appear in a 2019 article. They are listed with confidence `low` and left out unless `--include-old-partners` is set. Results barely change either way.
- **Phase 3 and 4 numbers come from demo data.** The emails, holdout plan and power table are real and usable now. Funnel and channel results need CodePath's own exports, which only CodePath can run. The templates and `validate.py` let them do it without sharing personal data.
- **The exposure model is only unbiased when exposure isn't driven by intent.** A student who searches for CodePath was already interested. Holdouts are the causal answer; the exposure model is the best non-experimental cross-check.
- **Skills are tagged with a curated dictionary**, tested against known false positives. A trained extractor would catch more phrasing.
- **The clip finder ranks candidates; it does not decide.** Every clip needs a person to watch it before use.
