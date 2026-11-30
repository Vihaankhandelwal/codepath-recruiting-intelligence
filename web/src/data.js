// All datasets exported by ../export_dashboard.py, bundled at build time.
const files = import.meta.glob('./data/{blind,clusters,coverage,doubts,hubspot,loo,map,postings,recovery,roles,skills,states,targets,tests,campus_metrics,portfolio,portfolio_frontier,portfolio_sensitivity,site_check,site_check_history,ai_visibility,skills_weekly,skill_trends_real,job_meta,funder_prospects,funder_current,funder_meta,hub_summary,hub_employers,remote_employers}.json', { eager: true, import: 'default' })

const D = {}
for (const [p, j] of Object.entries(files)) {
  const name = p.split('/').pop().replace('.json', '')
  D[name] = Array.isArray(j) ? j : j && Array.isArray(j.rows) ? j.rows : j
}
export default D

export const metric = (name) => {
  const r = (D.campus_metrics || []).find((m) => m.metric === name)
  return r ? +r.value : null
}
export const find = (rows, key, value) => (rows || []).find((r) => String(r[key]) === String(value)) || {}

const nf = new Intl.NumberFormat('en-US')
export const fmt = {
  n: (v) => (v == null || Number.isNaN(+v) ? '—' : nf.format(Math.round(+v))),
  d1: (v) => (v == null ? '—' : (+v).toFixed(1)),
  d2: (v) => (v == null ? '—' : (+v).toFixed(2)),
  pct: (v) => (v == null ? '—' : `${Math.round(+v * 100)}%`),
  pct1: (v) => (v == null ? '—' : `${(+v * 100).toFixed(1)}%`),
  pts: (v) => (v == null ? '—' : `${+v >= 0 ? '+' : ''}${(+v).toFixed(1)}`),
  usd: (v) => (v == null ? '—' : `$${nf.format(Math.round(+v))}`),
}
export const ordinal = (p) => {
  const n = Math.round(p * 100)
  const s = n % 100 >= 11 && n % 100 <= 13 ? 'th' : { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'
  return `${n}${s}`
}
