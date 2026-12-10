# CodePath Recruiting Intelligence

[![Tests](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/tests.yml)
[![Publish website](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/pages.yml/badge.svg)](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/pages.yml)
[![Weekly monitors](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/monitors.yml/badge.svg)](https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence/actions/workflows/monitors.yml)

**Live site: https://vihaankhandelwal.github.io/codepath-recruiting-intelligence/**

A student consulting project for CodePath (SJSU Marketing Association, Fall 2026). It answers the question that comes before every outreach campaign: **which colleges should CodePath partner with next, why each one, and what to send them.** Everything runs on public data, the site needs no login or server, and GitHub Actions refreshes it every week.

## Start here

| If you want to... | Go to |
| --- | --- |
| Use the results | The [live site](https://vihaankhandelwal.github.io/codepath-recruiting-intelligence/): college map and target lists, the 10-hub plan, outreach emails for any college, and **Ask It Anything** |
| Read what it found and how to hand it over | [`docs/report_recruiting_intelligence.md`](docs/report_recruiting_intelligence.md) |
| Read the final-report sections | [`docs/final_report_sections.md`](docs/final_report_sections.md) (email mock-up #2, course page fixes, three new pages, Recruiting Intelligence) |
| Paste the website fixes into HubSpot | [`website_code/`](website_code/README.md): course page answer blocks, FAQs and schema, three new pages, before/after videos |
| Import targets into HubSpot | [`data/hubspot_import.csv`](data/hubspot_import.csv) (147 colleges), or the Downloads section of the site |
| Rebuild everything | `pip install -r requirements.txt && ./run_all.sh` |
| Change the website | [`web/`](web/README.md) (React + Vite) |

## What's in the repo

| Folder or file | What it is |
| --- | --- |
| `campus_engine.py`, `blind_test.py`, `portfolio.py`, `job_market.py`, `earnings_gap.py` | **Where to recruit**: scores 2,085 colleges, checks the model, picks the best set of hubs, adds local jobs and graduate earnings |
| `skills_radar.py`, `skill_trends.py`, `doubts_and_clips.py`, `cut_clips.py`, `clip_bandit.py` | **What to say**: skills employers ask for, student doubts matched to clips from CodePath's videos |
| `phase3_nudges.py`, `uplift_nudges.py`, `phase4_attribution.py`, `mix_model.py`, `website_bandit.py`, `bandit_server.py` | **Remind and measure**: reminder planner, A/B test kit, channel credit, school holdouts, website headline tests (ready for CodePath's data; demo data until then) |
| `choice_study.py`, `early_warning.py`, `impact_eval.py`, `demand_forecast.py` | Further tools that need CodePath's own data (simulated until it's shared) |
| `site_check.py`, `ai_visibility.py`, `sponsors.py`, `funders.py` | Weekly and monthly monitors: codepath.org checker, AI-visibility tracker, employers near each hub, foundation prospects |
| `validate.py`, `templates/` | Input checks and one example file per input; any file with personal data is refused |
| `export_dashboard.py`, `dashboard_data/`, `web/` | The website and the JSON behind it |
| `data/` | Every output, as CSV |
| `website_code/` | HubSpot-ready code for the course page fixes and new pages, previews and videos |
| `docs/` | Report sections and the project slides outline |
| `tests/` | 141 automated tests (`python3 -m pytest -q tests/`) |
| `.github/workflows/` | `tests.yml` (every push), `pages.yml` (publishes the site), `monitors.yml` (Mondays), `business-data.yml` (monthly) |

## The full system

It builds every data-science project we proposed into one recruiting system: where to recruit, who would apply, what to say, how to remind, whether it worked, who to keep, what CodePath causes, and how many seats to plan for.

| Stage | Question | Script | Data |
| --- | --- | --- | --- |
| Where | Which colleges should CodePath partner with next? | `campus_engine.py`, `blind_test.py` | **Real** (College Scorecard) |
| Who | Which course changes win the most applicants? | `choice_study.py` | Survey ready to field (simulated students until then) |
| What | What do employers ask for, and which skills are suddenly rising? | `skills_radar.py`, `skill_trends.py` | **Real** job feeds (trend demo until 6+ weekly snapshots exist) |
| What | Which video moments answer students' doubts, and which convert? | `doubts_and_clips.py`, `cut_clips.py`, `clip_bandit.py` | **Real** transcripts (conversion demo until clips are posted) |
| How | Who gets which reminder today, and did the new email win? | `phase3_nudges.py` | CodePath's application data (demo until shared) |
| How | Whom does a reminder actually help? | `uplift_nudges.py` | A one-cycle randomized pilot (simulated until run) |
| How | Which headline should each website visitor see? | `website_bandit.py`, `bandit_server.py`, `website_engine/website_snippet.js` | CodePath's site (simulated traffic until installed) |
| Did it work | What does each channel add, and where should the next dollar go? | `phase4_attribution.py`, `mix_model.py` | CodePath's outreach records (demo until shared) |
| Keep | Who is about to stop a course, and what keeps them? | `early_warning.py` | Anonymized course activity (simulated until shared) |
| Prove | What does CodePath itself add to internships and pay? | `impact_eval.py` | Anonymized outcomes + waitlist (simulated until shared) |
| Plan | How many applications, sections and TAs next term? | `demand_forecast.py` | Application counts by term (simulated until shared) |

**See the results:** `web/` is a standalone website of the finished, real-data results (no login, no Claude account): the college map and target lists, why the ranking can be trusted, employer skills, student doubts and clips, CodePath's public 2025 numbers, downloadable deliverables, an **Outreach kit** (a one-page brief plus personalized department and career-center emails for any of the 2,071 non-partner colleges, and a mail-merge CSV for the top 100), and **Ask It Anything** (the "Ask the project" section), an in-browser AI chatbot that answers from the project's data, the team's 11 weeks of research (`web/src/research.js`) and CodePath's public record (no API key, no server, every answer sourced). `web/scripts/check_assistant.py` checks its routing on 38 questions, on every push. The tools that need CodePath's own data stay in this repo, ready for when that data is shared. `cd web && npm install && npm run dev` runs it locally; `npm run build:single` makes one HTML file anyone can open; `.github/workflows/pages.yml` publishes it with GitHub Pages. See `web/README.md`.

`validate.py` checks every CodePath file before any tool touches it. `tests/` holds 141 automated tests, run on every push by `.github/workflows/tests.yml`. `run_all.sh` rebuilds every output and runs them. `export_dashboard.py` feeds the live dashboard.

Every tool that needs CodePath's data runs today on **simulated data where the right answer is known**, and the tests check that it finds that answer. That is the honest way to show a tool works before the real data exists; none of those numbers describe CodePath.

No names, emails or other personal data are used anywhere. Every tool refuses a file that contains them.

---


## Added in the final round (all on public data, ready now)

| Module | What it does | How it's checked |
| --- | --- | --- |
| `portfolio.py` | **Partnership portfolio optimizer.** Picks the best *set* of K new partners as a maximal-covering location problem (Church & ReVelle), solved exactly with HiGHS: a new partner also reaches colleges within 25 or 50 miles (shared Tech Fellow, joint info sessions, regional cohort), colleges already near a partner get no extra credit, and a mission weight trades reach against minority-serving and high-Pell colleges. Reports the gain over ranking one by one (+8% for 10 partners at 50 miles), the greedy heuristic's gap (within 0.5% of optimal everywhere), the reach-versus-mission frontier and sensitivity to the spillover assumption. | Brute-force equality on small instances, baselines never beat the optimum, coverage rules (`tests/test_portfolio.py`) |
| `campus_engine.py: explain_fit` | **Why this score.** Exact per-college decomposition of the fit model's log-odds into one term per trait (exact SHAP for a linear model), shown as bars in each outreach brief. The full-data model tracks the published out-of-fold score at Spearman 0.977. | Terms sum to the model's log-odds (`tests/test_campus.py`) |
| `job_market.py` | **Local job-market layer.** Places every college in its Census metro area (point in polygon) and joins BLS OEWS tech employment and software-developer wages, then offers a job-aware ranking (±25%). Data is fetched by the weekly workflow. | Real file formats, suppressed values, polygon and nearest matching (`tests/test_job_market.py`) |
| `site_check.py` | **Website checker.** The Week 8 review as automated tests for codepath.org: dead Apply buttons, broken links, out-of-date terms, numbers that disagree across pages, internal wording. | Each Week 8 problem caught on fixtures (`tests/test_site_check.py`) |
| `ai_visibility.py` | **AI-visibility tracker.** The Week 10 benchmark automated: 15 student prompts × 3 repeats per provider through the official APIs, logging mentions, rank and competitors. Runs for any provider whose key is a repository secret (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`). | Parsing and fake-provider runs (`tests/test_ai_visibility.py`) |
| `earnings_gap.py` | **Where CS graduates earn least.** College Scorecard field-of-study earnings for CS graduates at each college, compared with the state median (1,043 of 2,085 colleges have data), so CodePath can see where its outcomes add the most. | ID matching, rate-limit handling and the gap arithmetic (`tests/test_earnings_gap.py`) |
| `sponsors.py` | **Employers near each hub.** For each of the 10 recommended hubs, the employers with open intern and new-grad tech roles within 50 miles (from the skills radar's job boards) plus the metro's software jobs (BLS). | Location parsing, distance matching, display names (`tests/test_sponsors.py`) |
| `funders.py` | **Foundation prospects** (optional, outside the project's scope): link prediction on IRS Form 990 grant filings to list foundations that fund CodePath's peers but not CodePath. Donor-advised funds and giving platforms are left out, since there is no one there to pitch. Runs monthly. | Parsing, ranking and pass-through exclusion (`tests/test_funders.py`) |
| `.github/workflows/monitors.yml` | Runs the website checker, the skills radar snapshot, the job-market refresh, the AI-visibility tracker and the hub employers every Monday, commits the results and redeploys the site. `business-data.yml` refreshes earnings and foundation data monthly. | Every step's result is committed, so a failed source keeps last week's data |
| `web/src/ai.js` | **In-browser AI for "Ask the project".** Search by meaning with all-MiniLM-L6-v2 (per-channel int8, 23 MB, cosine 0.99 to the original, served from the site), plus optional AI answers from a small local language model that writes only from retrieved project data. A button deletes the cached models. Nothing is sent to a server. | `web/scripts/check_assistant.py` and paraphrase tests in headless Chrome |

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

### What employers want (real data, refreshed every Monday)

- First run (Nov 26, 2026): 261 early-career tech postings from 27 companies. Python appeared in 75%, data structures and algorithms in 44%, and LLM/generative-AI skills in 34%.
- Latest run (Dec 8, 2026): 282 postings from 32 companies. Python 74%, data structures and algorithms 43%, LLM/generative AI 32%. Weekly snapshots are in `data/skills_history/`.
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

### Who would apply: Student Choice Simulator (survey ready; results below are simulated students)

- **Survey design.** A choice-based conjoint: students see pairs of possible CodePath courses (weekly hours 3/5/8/10, college credit, certificate, live / self-paced / hybrid, start term, interview prep, employer access) plus "I wouldn't apply to either". 4 versions × 12 questions, built by a level-balanced swap search that lowers D-error (every level is shown equally often; a pure D-error search would only ever show 3 and 10 hours). `data/choice/survey.md` is ready to paste into Google Forms or Qualtrics.
- **Model.** Hierarchical Bayesian multinomial logit (Gibbs sampling with a Metropolis step per student), so every student gets their own part-worths with uncertainty.
- **Check.** 400 simulated students with preferences we set (anchored to our survey: time is the top barrier). The model recovers the population preferences (correlation 0.99) and predicts held-out choices better than a one-size-fits-all logit (61% vs 59% hit rate; random is 33%).
- **What it produces** (simulated): what each feature is worth in weekly hours (a guaranteed first-round interview ≈ 2.4 hours a week, interview prep ≈ 1.8, college credit ≈ 1.6), the share who would apply to any course design by group, and an interactive simulator in the dashboard.

### Clip engine, extended (cutting tested on a synthetic video; conversion simulated)

- `cut_clips.py` turns each approved clip into a **1080×1920 vertical video**: it finds the speaker by motion, frames a 9:16 crop that follows them (only on clear moves, so it doesn't jitter), burns in large captions from the YouTube cues and writes a manifest with a UTM-tagged link per clip. Tested end to end on a generated video; CodePath supplies the MP4s of its own videos.
- `clip_bandit.py` reads weekly views and sign-ups per clip and splits next week's promotion by **Thompson sampling**. In a 10-week simulation it brought in **770 more sign-ups (+40%) than promoting every clip equally**, from the same views, and found the best clip. It also ranks which doubt, once answered, converts best.

### Skills radar, extended

- `skill_trends.py --snapshot` saves each run; once 6+ weekly snapshots exist, binary segmentation with a BIC penalty flags **sudden shifts** in a skill's share of postings. In a 26-week simulation it found every planted jump (e.g. AI-agent skills 8% → 18%) within 3 weeks, and no false shifts. The first real snapshot was saved on Nov 29, 2026.

### Uplift-targeted reminders (needs a one-cycle pilot; results below are simulated)

- A randomized pilot (no reminder / general / targeted) lets **uplift models** (T-learner, X-learner, logistic with interactions) estimate how much each reminder changes each applicant's chance of finishing. **Off-policy evaluation** (inverse-propensity and doubly-robust) estimates any targeting rule's result before it is switched on; its 95% intervals covered the truth for nearly every policy.
- In 20,000 simulated applicants: about half are helped by a reminder, 16% are put off by one more email. The X-learner policy sends **19% fewer reminders** than reminding everyone and gets slightly more finishers, so each 1,000 reminders produce **41 extra finishers vs 29**. The usual fix (remind the 50% most at risk) does worse than either.

### Adaptive website engine (needs CodePath's web team; results below are simulated traffic)

- Six headlines, each answering one known doubt. Context is privacy-safe only: traffic source, device, application phase. A per-message Bayesian logistic model is refit nightly and **Thompson sampling** picks the headline; 10% of visits stay random so results can always be measured, and every visit logs its probability so any rule can be evaluated offline.
- `bandit_server.py` serves it (`/variant`, `/event`, `/health`, safe default on any bad input) and `website_engine/website_snippet.js` adds it to a page with a 300 ms fallback. Tested end to end.
- 45 simulated days × 1,500 visitors: **48% more apply starts than the static page**. To be clear about where that comes from: while applications are open the gain is small (+4% in the first month, while it learns); most of it comes after applications close, when it switches to the waitlist message on its own. A classic A/B test never caught up. The offline estimate of its final policy was within 5% of the truth.

### Outreach mix model + regional experiments (needs CodePath's outreach records; results below are simulated)

- **Mix model**: weekly applications per region = region size × (seasonal baseline + each channel's effect), with **carryover** (geometric adstock) and **saturation** (Hill curves), fitted with Bayesian-style priors and a bootstrap over regions. Weekly data is autocorrelated, so it is down-weighted to its effective sample size.
- **Regional experiment** read out with **synthetic control** and a placebo test. In the simulation, info sessions are scheduled when interest is already high, so weekly data alone over-credits them: the model said **909** extra applications for the test, the experiment measured **552** (90% CI 327–777, p = 0.005) against a true **574**.
- **Calibration**: feeding the experiment back in brought the model's estimate to 566 and cut its average channel error from 1.5 to 0.9 points. Back-test error on 12 held-out weeks: 3%.
- **Planner**: response curves and the budget split that maximizes applications, never beyond 3× what has been tried. Same budget, **+10% applications** (90% range 8–12%) in the simulation. Unit costs are placeholders for CodePath to set.

### Course completion early warning (needs anonymized course activity; results below are simulated)

- Kaplan-Meier curves show *when* students stop; a discrete-time hazard model predicts each active student's chance of stopping next week from this week's activity.
- Trained on one simulated cohort, checked on another: **AUC 0.83**; flagging the riskiest 10% each week catches **49%** of next week's dropouts. It finds the week-3 stall that was built in. The weekly risk list gives reasons in plain words.
- A randomized support test among flagged students: a **TA check-in kept 15 more points** of them enrolled at week 6 (95% CI 3–26); deadline extensions and study groups showed small effects that weren't statistically clear.

### Impact evaluation (needs anonymized outcomes; results below are simulated)

- Propensity score matching (5 nearest neighbors within a caliper, with regression bias correction), balance checks (every covariate under 0.1 SD after matching), bootstrap CIs, an IPW cross-check and an **E-value** for how strong an unmeasured factor would need to be. A methods note for funders is written automatically (`data/impact/demo_methods_note.md`).
- The design matters more than the method. Simulated true effect: +12 points on internships. **Compared with waitlisted applicants: +10.9 (95% CI 7.7–14.2), truth recovered.** Compared with students who never applied: +14.4, an overstatement, because their motivation differs and can't be matched. So we recommend the waitlist comparison, or an admission lottery if seats ever run short.
- Salary is measured only for students who got a tech job; in the simulation that comparison runs about $1,000 high, and the note says so.

### Demand forecast and staffing (needs application counts by term; results below are simulated)

- Log applications by course × region with term-of-year effects, the number of partner schools as a known driver, and trends shrunk toward a shared trend (so a course with 3 terms of history doesn't extrapolate wildly). Forecasts are reconciled so courses and regions add up to the total, with 80% ranges.
- Back-test on 3 held-out terms: **6% course-level error vs 14% for "same term last year"**. It turns the forecast into enrollments, sections of 30 and TAs (1 per 25 students) per course.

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

# Extended tools: --demo runs each on simulated data with a known answer; real inputs are in templates/
python3 choice_study.py --demo                     # or --design-only, then --responses answers.csv --design data/choice/design.csv
python3 uplift_nudges.py --pilot pilot.csv
python3 mix_model.py --weekly weekly_outreach.csv --experiment geo_test.csv
python3 website_bandit.py --refit logs/website_events.csv --model data/website/model.json   # nightly
python3 bandit_server.py --model data/website/model.json --port 8787
python3 early_warning.py --activity course_activity.csv --week 3
python3 impact_eval.py --outcomes outcomes.csv
python3 demand_forecast.py --history demand_history.csv --plan partner_plan.csv
python3 cut_clips.py --videos path/to/codepath_mp4s --vtt raw/clips --out clips_out/
python3 clip_bandit.py --performance clip_performance.csv
python3 skill_trends.py --snapshot                 # weekly; then --history data/skills_history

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
- (extended tools) a survey answer to a question not in the design, a pilot arm other than none/general/targeted, a missing region-week, a website log with an impossible probability, rows after a student stopped, salaries outside $10k–$500k, a term not like `2026-Fall`, sign-ups above views

Nothing is written when a check fails.

| Template | Used by | One row per |
| --- | --- | --- |
| `choice_design_template.csv`, `choice_responses_template.csv` | `choice_study.py` | survey question / answer (respondent_id, version, task, choice 1/2/0, optional cc, first_gen) |
| `uplift_pilot_template.csv` | `uplift_nudges.py` | applicant in the pilot (arm, finished, numeric features known before the reminder) |
| `weekly_outreach_template.csv`, `geo_test_template.csv` | `mix_model.py` | region-week (applications + one column per channel); one experiment |
| `website_logs_template.csv` | `website_bandit.py --refit` | logged visit (source, device, phase, arm, propensity, applied) |
| `course_activity_template.csv` | `early_warning.py` | student-week while enrolled |
| `outcomes_template.csv` | `impact_eval.py` | student (codepath 0/1, internship, salary, covariates) |
| `demand_history_template.csv`, `partner_plan_template.csv` | `demand_forecast.py` | term × course × region; planned partners per region |
| `clip_performance_template.csv` | `clip_bandit.py` | clip-week (views, sign-ups) |

## Testing

`python3 -m pytest -q tests/` runs 141 tests in under two minutes. All pass; 5 of them need the College Scorecard file in `raw/` and are skipped without it. GitHub Actions runs them, plus a lint check, a website build and the assistant routing check, on every push.

| Area | What is checked |
| --- | --- |
| Campus engine | Recovers hidden partners on synthetic data. Shrinkage pulls small schools more. Runs with missing columns. Same input gives the same output. Score ranges are consistent. Partners are never listed as targets. Clean HubSpot domains. Cluster rules. On real data: all 14 partners matched, the blind test on later-found partners, FIU and Miami Dade flagged minority-serving, no gaps in scores, beats random and helps small partners, output files agree with each other. |
| Clip finder | Caption parsing. The right window for every doubt on a test transcript. A clear message when no captions are found. Off-topic videos are skipped. The review file covers every doubt. |
| Phase 3 | Assignment is stable, balanced and independent across tests. Sample sizes match the standard formula. False-alarm rate and power by simulation. CI coverage. Every readout call. Zero and 100% conversion. Each reminder rule. Unsubscribes. The 2-day gap, no repeats and the 5-per-term cap over 14 simulated days. Every rule has an email, and the test variant goes only where one exists. |
| Phase 4 | Markov result matches a hand calculation. No crash with zero enrollments. The real holdout plan is balanced in every stratum and reproducible. Power grows with schools. Paths follow time order. Exposure model recovers known effects. Holdout split is balanced in every size group. Holdout CI coverage and false-alarm rate by simulation. p-value never reported as 0. |
| Input checks | All templates pass. Personal-data columns and hidden emails are refused. Funnel order, bad dates, future dates, duplicates, empty files, bad 0/1 values, test results with no control or impossible counts, touchpoint consistency, holdout arms. |
| Command line | Every script runs end to end on demo data and on the templates. Bad files stop with a readable message and write nothing. Missing arguments explain themselves. |
| Skills radar | Known false positives avoided ("JavaScript" isn't Java, "social security" isn't a security skill). Role families. A full offline run from saved feeds. Change points found within 3 weeks of where they were planted; none on a flat series. |
| Choice simulator | Every level shown equally often, no identical pairs. Recovers known preferences (correlation > 0.95), beats a one-size logit on held-out questions, sensible acceptance rate. Fewer hours and credit raise applications; group differences that were built in show up. Bad answers refused. |
| Uplift reminders | Models rank applicants by true lift (top 30% captures 2×+ random). Targeted policies beat blanket reminders per email. Off-policy 95% intervals cover the true value. |
| Mix model + geo tests | Adstock and Hill by hand. The experiment's interval covers the true lift (p < 0.05) and calibration moves the model toward it. Calibration lowers channel error. Planner keeps the budget and stays within 3× of what was tried. Missing region-weeks refused. |
| Website engine | Beats the static page and the A/B test on regret. Logged probabilities valid, 10% holdout, offline estimate close to the truth. Server end to end: variant, event logging, health, safe default on bad input or missing model. |
| Early warning | AUC > 0.75, flagged students 3×+ the base dropout rate, calibrated within 5 points. Finds the week-3 stall and the TA check-in effect. Rows after a dropout refused. |
| Impact evaluation | Balance under 0.1 after matching; the interval covers the true effect; closer than the raw gap; E-value > 1; methods note carries the numbers. |
| Demand forecast | Courses and regions add up to the total; ranges ordered; beats "same term last year"; staffing arithmetic exact. |
| Portfolio optimizer | Matches brute force on small instances; no baseline ever beats the optimum; colleges already near a partner get no extra credit; greedy stays within 0.5% of optimal. |
| Job-market layer, earnings gap | Real BLS and Census file formats, suppressed values skipped, point-in-polygon and nearest-metro matching; Scorecard ID types and rate limits handled. |
| Website checker, AI-visibility tracker | Each Week 8 website problem caught on fixtures; answers parsed for mentions, rank and competitors; fake-provider runs. |
| Employer sponsors, funder prospects | Free-text job locations placed correctly; board names shown as company names; donor-advised funds left out of the prospect list but kept as CodePath funders. |
| Clip cutting + learning | Repeated caption lines dropped, cues re-timed; crop follows clear moves and ignores small ones; a real 1080×1920 clip is cut with the crop on the speaker; the bandit beats equal promotion and finds the best clip. |

The real-data campus tests run when the Scorecard file is in `raw/` (or `SCORECARD=path`); otherwise they are skipped.

## Limits

- **Only 15 current CodePath partners are public** (14 match a school in the data). CodePath reports 65 institutions running its courses for credit (2025). Three more schools appear in a 2019 article. They are listed with confidence `low` and left out unless `--include-old-partners` is set. Results barely change either way.
- **Everything marked simulated is a demonstration that the tool finds a known answer, not a finding about CodePath.** The emails, holdout plan, power table, choice survey, website snippet and server, clip cutter and methods-note generator are real and usable now. Results need CodePath's own exports (or a survey/pilot CodePath approves). The templates and `validate.py` let them run without sharing personal data.
- **Simulations are only as realistic as their assumptions.** Effect sizes in the demos (e.g. the website's 48%, the clip bandit's 40%) depend on how different the options were made; real gains are usually smaller. The tests check that each method recovers whatever the truth is, not that the truth is right.
- **The choice study will lean toward campuses we can reach**; weight by school type when fielding more widely. The website engine needs enough traffic per context to learn (roughly a few thousand visits a week).
- **Unit costs in the budget planner are placeholders** CodePath must set; the planner won't go beyond 3× what has been tried.
- **The exposure model is only unbiased when exposure isn't driven by intent.** A student who searches for CodePath was already interested. Holdouts are the causal answer; the exposure model is the best non-experimental cross-check.
- **Skills are tagged with a curated dictionary**, tested against known false positives. A trained extractor would catch more phrasing.
- **The clip finder ranks candidates; it does not decide.** Every clip needs a person to watch it before use.
