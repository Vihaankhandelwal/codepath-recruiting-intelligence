# Recruiting Intelligence: Final Report Section

**Live site:** https://vihaankhandelwal.github.io/codepath-recruiting-intelligence/
**Code and data:** https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence

## What it is

Recruiting Intelligence is a free website that helps CodePath answer three questions:

1. **Which colleges should CodePath partner with next?** It scores 2,085 U.S. colleges that have a computer science program, 670 of them minority-serving, by how closely each one resembles CodePath's current partners. It then suggests a set of 10 hub colleges.
2. **Why is each college a good fit?** Every college gets a plain-English reason, along with local tech jobs and graduate earnings.
3. **How do we reach them?** Every college gets a one-page brief and two ready-to-send emails, one to the CS department and one to the career center. There is also a HubSpot import file.

It runs in any browser, with no login, no Claude account and no server, and it updates itself every week.

## Results at a glance

| What | Result |
| --- | --- |
| Colleges scored | 2,085 (670 minority-serving) |
| Top target | Northern Virginia Community College, then the University of Maryland, UC Berkeley, UT Dallas and Rutgers |
| 10-hub plan | Reaches 8.2% more students than the top 10 picked one by one; 46,643 CS students at the hubs and 60,223 more at 38 nearby colleges; all 10 hubs minority-serving or 40%+ Pell |
| Largest regional cluster | New Brunswick, NJ area: 30 target colleges, 21 minority-serving |
| Hidden-partner test | Known partners land at the 95th percentile (median over 20 splits) |
| Blind test | Three partners found later were already rated 86, 98 and 91 out of 100 |
| Outreach ready | A brief and two emails for each of 2,071 colleges; 147 colleges in the HubSpot file |
| Student doubts | 8 found; 5 have a usable clip in CodePath's own videos, 3 need a new recording |
| Skills (Dec 8, 2026) | 282 internship and new-grad postings from 32 companies: Python 74%, data structures and algorithms 43% |
| Website check (Dec 8, 2026) | Homepage says graduates earn $25K more than peers; six other pages say $20K |

## How to use it

Open the link above. The top menu jumps to each section.

| Section | What you can do |
| --- | --- |
| **Where** | See every scored college on a map and the top targets as a ranked list. Switch between the mission list (minority-serving or 40%+ Pell) and all colleges. Re-rank by local software jobs or by graduate earnings. Metro clusters show areas where one regional deal covers several colleges. |
| **Trust** | See how well the ranking finds CodePath's real partners when they are hidden from it. |
| **Plan** | Choose how many new partners (default 10), the reach radius (25 or 50 miles) and the goal (most students, or students plus mission). The map and list show the best set of colleges to sign. |
| **Skills** | The skills employers ask for in early-career postings, and how much of that demand each CodePath pathway covers. |
| **Doubts** | The 8 doubts that stop students from applying, with the evidence for each and the best clip from CodePath's own videos. |
| **Outreach** | Pick any of the 2,071 non-partner colleges to get a one-page brief and two personalized emails. Copy them, open them in your email app, or download all top-100 kits as a CSV for a mail merge or HubSpot sequence. |
| **Ask** | Type a question such as "Which schools in Texas should we target?" Answers come only from the project's data, the team's research and CodePath's public record, and each one shows its source. |
| **Downloads** | HubSpot import (147 colleges), top-100 target lists, outreach test plan, reminder emails and the course-choice survey. |

## How it works

**Data (all public):**
- U.S. Department of Education College Scorecard: enrollment, CS students, Pell share, first-generation share, minority-serving status, graduate earnings.
- Bureau of Labor Statistics (OEWS): tech jobs and software developer wages by metro area.
- Public company job boards: internship and new-grad postings, used for skills demand.
- CodePath's own YouTube captions: for the doubt clips.
- CodePath's public pages and filings: the 14 known partners and the public facts the assistant uses.

**Scoring.** The model learns what CodePath's 14 publicly known partners have in common across 7 traits: size, Pell share, first-generation share, CS share, minority-serving status, public or private, and 2-year or 4-year. It scores every other college from 0 to 100 on how closely it matches. Opportunity is fit multiplied by estimated CS students. Small colleges' CS share is shrunk toward the state average so that noisy numbers don't dominate, and missing minority-serving flags are filled in from enrollment.

**The 10-hub plan.** A hub also reaches colleges within 50 miles through a shared Tech Fellow, joint info sessions or a regional cohort. The optimizer picks the best set of 10 rather than the top 10 one at a time. It reaches 8.2% more students (weighted reach 114,804 vs 106,118), and all 10 hubs are minority-serving or high-Pell.

**Checks:**
- When CodePath's known partners are hidden from the model, it still ranks them at about the 95th percentile (median over 20 splits).
- Blind test: the first model was built on 11 partners. It rated three partners we found later at 86, 98 and 91 out of 100.
- Stability: 91 of the top 100 stay in the top 100 across at least 80% of 40 refits.
- 141 automated tests, run on every push by GitHub Actions.

**Keeping itself current.** GitHub Actions refreshes the data and rebuilds the site automatically:
- **Weekly:** a check of codepath.org for broken links, old dates and numbers that don't match, plus refreshes of skills, jobs and AI-visibility data.
- **Monthly:** College Scorecard, funder and earnings data.

## Trust and privacy

- **Public data only.** No student names, emails or personal data are used anywhere.
- **Personal data refused.** Every tool that will take CodePath's own data (reminders, A/B tests, channel credit, holdouts) works only with hashed applicant IDs. A checker refuses any file with an email, name, phone number or similar field before anything runs.
- **The assistant runs in the browser.** Search by meaning uses a small model (23 MB) served from the site itself. Optional AI answers come from a small local model that writes only from the retrieved project data. Nothing is sent to a server, and one button deletes the models from the browser.
- **Simulated results are labelled.** Tools that need CodePath's own data run on simulated data where the right answer is known, and the site labels that clearly. Those numbers are not findings about CodePath.

## Limits

- Only about 15 of CodePath's partners are public, and 14 match a college in the data. CodePath's full list would make the ranking sharper.
- The ranking says which colleges look like current partners. It cannot know a college's appetite for a partnership, so outreach is still the real test.
- Skills come from a curated keyword dictionary. The doubt clips are candidates, and a person should watch each one before use. 5 of 8 doubts have a usable clip, and 3 need a short new recording.
- Channel credit has only been tested on simulated journeys. A one-term school holdout is the reliable way to measure what works.

## What we need from CodePath

1. Pick three pilot hubs from the plan.
2. Share the full partner list.
3. Export the application funnel with hashed IDs only.
4. Share outreach touchpoints by channel.
5. Run one term of school holdouts, using the outreach test plan in Downloads.

## Handoff and maintenance

- **Code:** everything is in the GitHub repository above. `README.md` covers every tool, and `web/README.md` covers the site.
- **Rebuild everything:** run `./run_all.sh`.
- **Hosting:** GitHub Pages republishes on every push. To move it under CodePath's own GitHub account, fork the repository and turn on Pages.
- **Optional secrets:** `SCORECARD_API_KEY` (free from api.data.gov) makes the monthly College Scorecard refresh reliable. `OPENAI_API_KEY`, `GEMINI_API_KEY` and `ANTHROPIC_API_KEY` turn on the weekly AI-visibility tracker.
- **Upkeep:** none is required week to week. Once a term, it's worth checking that the site still loads and the weekly checks are passing.
