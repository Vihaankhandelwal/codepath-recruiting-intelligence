// Copies the dashboard datasets (made by ../export_dashboard.py) and the ready-to-use files into src/
// so the site can bundle them.
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const data = path.resolve(here, '../src/data'), files = path.resolve(here, '../src/files');
fs.mkdirSync(data, { recursive: true }); fs.mkdirSync(files, { recursive: true });
let n = 0;
for (const f of fs.readdirSync(path.join(root, 'dashboard_data'))) if (f.endsWith('.json')) { fs.copyFileSync(path.join(root, 'dashboard_data', f), path.join(data, f)); n++; }
const deliverables = {
  'hubspot_import.csv': 'data/hubspot_import.csv', 'holdout_plan.csv': 'data/phase4/holdout_plan.csv',
  'top_targets.csv': 'data/top_targets.csv', 'top_targets_mission.csv': 'data/top_targets_mission.csv',
  'reminder_emails.md': 'templates/reminder_emails.md', 'choice_survey.md': 'data/choice/survey.md',
};
for (const [to, from] of Object.entries(deliverables)) fs.copyFileSync(path.join(root, from), path.join(files, to));
console.log(`synced ${n} datasets and ${Object.keys(deliverables).length} downloadable files`);
