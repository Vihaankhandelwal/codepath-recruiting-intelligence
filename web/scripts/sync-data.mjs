// Copies the dashboard datasets (made by ../export_dashboard.py) into src/data so the site can bundle them.
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const from = path.resolve(here, '../../dashboard_data'), to = path.resolve(here, '../src/data');
fs.mkdirSync(to, { recursive: true });
let n = 0;
for (const f of fs.readdirSync(from)) if (f.endsWith('.json')) { fs.copyFileSync(path.join(from, f), path.join(to, f)); n++; }
console.log(`synced ${n} datasets from dashboard_data/`);
