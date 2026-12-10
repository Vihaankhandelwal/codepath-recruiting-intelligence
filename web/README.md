# CodePath Recruiting Intelligence: website

A standalone React site that shows the project's finished, real-data results. It needs no Claude account, no login and no server.

## Three ways to use it

| You want to... | Run | You get |
| --- | --- | --- |
| Run it on your laptop | `npm install` then `npm run dev` | http://localhost:5173 |
| Send it to someone | `npm run build:single` | `dist-single/index.html`: one file that opens in any browser, even offline |
| Put it on the web | `npm run build` | `dist/`, ready for GitHub Pages, Netlify or Vercel (see below) |

Every command first copies the latest results from `../dashboard_data/` (made by `python3 export_dashboard.py`). Rerun the Python pipeline (`./run_all.sh`), then rebuild, and the site updates.

## Hosting

- **GitHub Pages.** The workflow in `.github/workflows/pages.yml` builds and publishes the site on every push to `main`. Turn it on in the repository under Settings → Pages → Source: GitHub Actions. Pages on a private repository needs a paid or education GitHub plan; on a public repository it is free.
- **Netlify Drop.** Run `npm run build`, then drag the `dist` folder onto https://app.netlify.com/drop to get a public link in seconds.

## What's on the page

In order: CodePath today (sourced 2025 numbers), where to recruit (map, target lists, clusters, states), why the ranking can be trusted, the partner plan (best set of hubs, with sliders), grow (employers near each hub, where graduates earn least, and an optional list of foundations), employer skills and pathway coverage, student doubts with matching clips, the outreach kit (a brief and two emails for any of the 2,071 non-partner colleges), live monitors, **Ask It Anything**, and downloadable deliverables (HubSpot import, target lists, outreach test plan, reminder emails, course-choice survey).

## Ask It Anything

`src/assistant.js` answers questions in the browser from the bundled datasets, the team's 11 weeks of research (`src/research.js`) and a short set of sourced public facts about CodePath (impact report, Form 990 via ProPublica, partner announcements). It routes each question to a college, a state, a topic or a written answer, shows the source, and says so when it doesn't know.

`src/ai.js` adds two optional layers, both running in the browser:

- **Search by meaning.** all-MiniLM-L6-v2 (int8, 23 MB, served from this site) finds the right answer for paraphrases, such as "are they a scam?" for "Is CodePath legit?".
- **AI answers.** When a visitor turns them on, a small language model (Qwen2.5 0.5B, about 500 MB, downloaded once from Hugging Face) rewrites the answer in plain prose using only the retrieved project data. The question never leaves the browser. A button deletes both models.

To add an answer, add an entry to `FAQ` (project) or `CODEPATH` (public facts, with its source link) in `src/assistant.js`, or a section to `src/research.js`. Then check routing: `npm run build && npx vite preview --port 4173`, and in another terminal `python3 scripts/check_assistant.py` (needs Playwright and Chrome). GitHub Actions runs the same check on every push.
