# CodePath Recruiting Intelligence: website

A standalone React site that shows every result from the project. It needs no Claude account, no login and no server.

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

Sections marked "simulated" run on synthetic data where the right answer is known. They show that the tool finds that answer; they are not findings about CodePath.
