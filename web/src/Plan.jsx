import { useMemo, useState } from 'react'
import { geoAlbersUsa } from 'd3-geo'
import D, { fmt } from './data'
import { Stage, Panel, Tabs, Table, Tag } from './ui'

const ALL = D.map || []
const MI = 3958.8
const rad = Math.PI / 180
export function miles(a, b) {
  const h = Math.sin(((b.la - a.la) * rad) / 2) ** 2 + Math.cos(a.la * rad) * Math.cos(b.la * rad) * Math.sin(((b.lo - a.lo) * rad) / 2) ** 2
  return 2 * MI * Math.asin(Math.sqrt(h))
}
const proj = geoAlbersUsa().scale(1280).translate([480, 300])
const CAND = ALL.filter((s) => !s.p).sort((a, b) => b.o - a.o).slice(0, 300)
const PARTNERS = ALL.filter((s) => s.p)
const byName = Object.fromEntries(ALL.map((s) => [s.n, s]))
const mission = (s) => s.m || +s.pe >= 0.4

// ---------------------------------------------------------------- portfolio optimizer
export function Plan() {
  const rows = D.portfolio || []
  const [k, setK] = useState(10)
  const [radius, setRadius] = useState(50)
  const [w, setW] = useState(1)
  const row = rows.find((r) => r.k === k && r.radius_mi === radius && r.mission_weight === w && r.alpha === 0.25)
  const chosen = useMemo(() => (row ? row.colleges.split(' | ').map((n) => byName[n]).filter(Boolean) : []), [row])
  const reached = useMemo(() => {
    const sel = new Set(chosen.map((c) => c.n))
    return CAND.filter((c) => !sel.has(c.n) && chosen.some((p) => miles(p, c) <= radius) && !PARTNERS.some((p) => miles(p, c) <= radius))
  }, [chosen, radius])
  const pxPerMile = useMemo(() => {
    const a = proj([-98, 39]), b = proj([-98, 39 + radius / 69])
    return a && b ? Math.abs(a[1] - b[1]) : 0
  }, [radius])
  const fr = D.portfolio_frontier || []
  const sens = D.portfolio_sensitivity || []
  if (!rows.length || !row) return null
  const xy = (s) => proj([+s.lo, +s.la])
  return (
    <Stage id="plan" stage="Plan the next partners" question="The best set of colleges to sign, not just the best ten one at a time"
      lede="A new partner also helps the colleges near it through a shared Tech Fellow, joint info sessions or a regional cohort, the regional ecosystems in CodePath's 2026 roadmap. Colleges already near a partner get some of that help already. Picking the best set is a maximal-covering location problem, solved exactly as an integer program (HiGHS) across 300 candidates for every setting below.">
      <div className="plan-controls">
        <label className="field plan-k">New partners: <b>{k}</b>
          <input type="range" min="1" max="30" value={k} onChange={(e) => setK(+e.target.value)} aria-label="Number of new partners" />
        </label>
        <div><span className="kit-label">Hub reach</span><Tabs label="Hub radius" value={radius} onChange={setRadius} options={[{ v: 25, label: '25 miles' }, { v: 50, label: '50 miles' }]} /></div>
        <div><span className="kit-label">Goal</span><Tabs label="Objective" value={w} onChange={setW} options={[{ v: 0, label: 'Most students' }, { v: 1, label: 'Students + mission' }]} /></div>
      </div>
      <div className="grid two">
        <figure className="map plan-map">
          <svg viewBox="0 0 960 600" role="img" aria-label={`Map of the ${k} colleges chosen by the optimizer and the colleges they reach`}>
            <g className="m-base">{ALL.filter((s) => !s.p).map((s, i) => { const p = xy(s); return p && <circle key={i} cx={p[0]} cy={p[1]} r={1.1} /> })}</g>
            <g className="m-partner-ring">{PARTNERS.map((s, i) => { const p = xy(s); return p && <circle key={i} cx={p[0]} cy={p[1]} r={pxPerMile} /> })}</g>
            <g className="m-pick-ring">{chosen.map((s, i) => { const p = xy(s); return p && <circle key={i} cx={p[0]} cy={p[1]} r={pxPerMile} /> })}</g>
            <g className="m-reached">{reached.map((s, i) => { const p = xy(s); return p && <circle key={i} cx={p[0]} cy={p[1]} r={3.4}><title>{`${s.n} (reached through a nearby new partner)`}</title></circle> })}</g>
            <g className="m-partner">{PARTNERS.map((s, i) => { const p = xy(s); return p && <g key={i}><circle cx={p[0]} cy={p[1]} r={6} /><circle cx={p[0]} cy={p[1]} r={2.2} className="core" /><title>{`${s.n} (current partner)`}</title></g> })}</g>
            <g className="m-pick">{chosen.map((s, i) => { const p = xy(s); return p && <g key={s.n}><circle cx={p[0]} cy={p[1]} r={7.5} /><text x={p[0]} y={p[1] + 3.5}>{i + 1}</text><title>{s.n}</title></g> })}</g>
          </svg>
          <figcaption className="legend">
            <span><i className="k k-pick" />Chosen new partner</span><span><i className="k k-reached" />Nearby college it reaches</span>
            <span><i className="k k-partner" />Current partner</span><span className="muted">Rings show the {radius}-mile hub reach</span>
          </figcaption>
        </figure>
        <div className="stack">
          <div className="facts facts-2">
            <div className="fact"><span className="fact-v">{fmt.n(row.cs_students_partnered)}</span><span className="fact-l">CS students at the {k} new partner{k > 1 ? 's' : ''}</span></div>
            <div className="fact"><span className="fact-v">{fmt.n(row.cs_students_nearby)}</span><span className="fact-l">more at {row.nearby_colleges} nearby colleges a hub can reach</span></div>
            <div className="fact"><span className="fact-v">+{(row.gain_vs_top_k * 100).toFixed(1)}%</span><span className="fact-l">more reach than taking the top {k} one by one</span></div>
            <div className="fact"><span className="fact-v">{Math.round(row.mission_share * 100)}%</span><span className="fact-l">of picks minority-serving or 40%+ Pell</span></div>
          </div>
          <Panel title="The chosen colleges" note="Numbered as on the map. Opportunity = fit score × estimated CS students.">
            <ol className="plan-list">{chosen.map((s) => <li key={s.n}><b>{s.n}</b>, {s.s} <span className="muted">· opportunity {fmt.n(s.o)}{mission(s) ? ' · mission' : ''}</span></li>)}</ol>
          </Panel>
        </div>
      </div>
      <div className="grid two mt">
        <Panel title="Reach versus mission, for 10 new partners" note="Re-solving with a rising mission weight. Each point is an optimal set; the curve is the trade-off CodePath chooses on.">
          <Frontier rows={fr} />
        </Panel>
        <Panel title="How much the answer depends on our assumptions">
          <ul className="plain">
            <li><b>Greedy is near-optimal.</b> Adding one college at a time by marginal gain reaches {Math.round(Math.min(...rows.map((r) => r.greedy_ratio)) * 1000) / 10}% or more of the exact optimum in every setting, so the plan holds up even without a solver.</li>
            <li><b>The spillover share is an assumption.</b> A hub is assumed to reach 25% of a nearby college's opportunity. At 0%, 10% or 40% instead, {sens.filter((x) => x.alpha !== 0.25).map((x) => `${Math.round(x.overlap_with_default * 10)}`).join(', ')} of the 10 picks stay the same.</li>
            <li><b>Without spillover</b> the optimum is exactly the top-K list, so every gain shown comes from geography: avoiding overlap with current partners and placing hubs where several targets cluster.</li>
          </ul>
        </Panel>
      </div>
    </Stage>
  )
}

function Frontier({ rows }) {
  if (!rows.length) return null
  const W = 420, H = 210, P = 36
  const ys = rows.map((r) => r.reach_value), y0 = Math.min(...ys) * 0.97, y1 = Math.max(...ys) * 1.01
  const pts = rows.map((r) => ({ ...r, x: P + (W - 2 * P) * r.mission_share, y: H - P - (H - 2 * P) * ((r.reach_value - y0) / (y1 - y0)) }))
  const uniq = pts.filter((p, i) => i === 0 || p.mission_share !== pts[i - 1].mission_share)
  const best = Math.max(...ys)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="frontier" role="img" aria-label="Trade-off between reach and mission share">
      <line x1={P} y1={H - P} x2={W - P} y2={H - P} className="ax" /><line x1={P} y1={P / 2} x2={P} y2={H - P} className="ax" />
      <text x={W / 2} y={H - 6} className="lab" textAnchor="middle">Share of picks on the mission list</text>
      <text x={12} y={H / 2} className="lab" textAnchor="middle" transform={`rotate(-90 12 ${H / 2})`}>Reach</text>
      {[0, 0.5, 1].map((t) => <text key={t} x={P + (W - 2 * P) * t} y={H - P + 14} className="tick" textAnchor="middle">{Math.round(t * 100)}%</text>)}
      <polyline points={uniq.map((p) => `${p.x},${p.y}`).join(' ')} className="fl" />
      {uniq.map((p) => <g key={p.mission_share}><circle cx={p.x} cy={p.y} r={5} className="fp" /><text x={p.x} y={p.y - 10} className="tick" textAnchor="middle">{Math.round((p.reach_value / best) * 100)}%</text></g>)}
    </svg>
  )
}

// ---------------------------------------------------------------- per-school explanation
const TRAITS = ['Size', 'Pell share', 'First-generation share', 'CS share of graduates', 'Minority-serving', 'Public', 'Two-year']
export function Why({ s }) {
  if (!s?.e?.length) return null
  const v = s.e.map((x) => x / 100)
  const m = Math.max(1, ...v.map(Math.abs))
  const order = v.map((x, i) => i).sort((a, b) => Math.abs(v[b]) - Math.abs(v[a]))
  return (
    <div className="why">
      <p className="why-h">What drives this fit score <span className="muted">(effect on the model's log-odds versus the average college)</span></p>
      {order.map((i) => (
        <div className="why-row" key={i}>
          <span className="why-l">{TRAITS[i]}</span>
          <span className="why-bar"><span className={v[i] >= 0 ? 'pos' : 'neg'} style={{ width: `${(Math.abs(v[i]) / m) * 50}%`, [v[i] >= 0 ? 'left' : 'right']: '50%' }} /></span>
          <span className="why-v">{v[i] >= 0 ? '+' : '−'}{Math.abs(v[i]).toFixed(2)}</span>
        </div>
      ))}
    </div>
  )
}
export function topDrivers(s, n = 2) {
  if (!s?.e?.length) return ''
  const v = s.e.map((x) => x / 100)
  const idx = v.map((x, i) => i).sort((a, b) => v[b] - v[a]).filter((i) => v[i] > 0.05).slice(0, n)
  const neg = v.map((x, i) => i).sort((a, b) => v[a] - v[b]).filter((i) => v[i] < -0.05).slice(0, 1)
  const lc = (i) => TRAITS[i].toLowerCase()
  return [idx.length ? `raised most by ${idx.map(lc).join(' and ')}` : '', neg.length ? `held back by ${lc(neg[0])}` : ''].filter(Boolean).join(', ')
}

// ---------------------------------------------------------------- live monitors
const BASELINE = [['ChatGPT', 13], ['Claude', 7], ['Google AI Overviews', 1], ['Gemini', 0]]
export function Monitors() {
  const sc = D.site_check || []
  const sh = D.site_check_history || []
  const av = D.ai_visibility || []
  const sw = D.skills_weekly || []
  const dates = [...new Set(sw.map((r) => r.date))].sort()
  const checked = sc[0]?.checked
  const real = sc.filter((r) => r.check && r.check !== 'none')
  const label = { dead_apply_link: 'Dead Apply button', broken_link: 'Broken link', stale_term: 'Out-of-date term', number_mismatch: 'Numbers disagree', internal_label: 'Internal wording' }
  const tone = { high: 'bad', medium: 'warn', low: 'ok' }
  const lastAv = av.length ? av.filter((r) => r.date === av[av.length - 1].date) : []
  return (
    <Stage id="monitors" stage="Live monitors" question="Checks that rerun themselves every week"
      lede="Three monitors run every Monday on GitHub Actions and update this page automatically: a website checker that turns the team's Week 8 review into automated tests for codepath.org, a skills radar that snapshots the job boards each week, and an AI-visibility tracker that reruns the team's Week 10 prompts. No server and no upkeep.">
      <div className="grid three">
        <Panel title="codepath.org apply path" note={checked ? `Last checked ${checked}. Dead buttons, broken links, out-of-date terms, mismatched numbers and internal wording.` : 'The first automated check runs on the next scheduled Monday, or right after this update is pushed.'}>
          {checked && (real.length
            ? <ul className="mon-list">{real.slice(0, 8).map((r, i) => <li key={i}><Tag tone={tone[r.severity] || 'warn'}>{label[r.check] || r.check}</Tag> <span>{r.page !== 'several' ? <b>{r.page}: </b> : null}{r.detail}</span></li>)}</ul>
            : <p><Tag tone="ok">All clear</Tag> No issues found on {Object.keys(label).length} kinds of check.</p>)}
          {sh.length > 1 && <p className="muted small">Issues per week: {sh.map((h) => h.issues).join(' → ')}</p>}
        </Panel>
        <Panel title="Skills radar, week by week" note={`${dates.length} weekly snapshot${dates.length === 1 ? '' : 's'} so far (since ${dates[0] || 'Nov 29, 2026'}). Change detection (binary segmentation) starts at 6 weeks.`}>
          {dates.length >= 2
            ? <Table dense cols={[{ h: 'Skill', k: 'skill' }, { h: 'First', f: (r) => fmt.pct(r.a), num: 1 }, { h: 'Latest', f: (r) => fmt.pct(r.b), num: 1 }]}
                rows={[...new Set(sw.map((r) => r.skill))].filter((k) => k !== 'Communication & teamwork').slice(0, 8).map((k) => ({ skill: k, a: sw.find((r) => r.skill === k && r.date === dates[0])?.share || 0, b: sw.find((r) => r.skill === k && r.date === dates[dates.length - 1])?.share || 0 }))} />
            : <p>Baseline saved: {sw.length ? `${sw[0].total_postings} postings, ${sw.length - 1} skills tracked` : 'pending'}. Each Monday adds a snapshot, so rising and falling skills show up here as real data.</p>}
        </Panel>
        <Panel title="Does AI recommend CodePath?" note={lastAv.length ? `Latest run ${lastAv[0].date}: 15 student prompts × 3 repeats per platform.` : 'Runs once an API key is added as a GitHub secret (OPENAI_API_KEY, GEMINI_API_KEY or ANTHROPIC_API_KEY). Until then, the team\'s manual Week 2 baseline:'}>
          {lastAv.length
            ? <Table dense cols={[{ h: 'Platform', k: 'platform' }, { h: 'Prompts', f: (r) => `${r.prompts_mentioned} of ${r.prompts}`, num: 1 }, { h: 'AI education', f: (r) => `${r.ai_education_prompts ?? 0} of 3`, num: 1 }]} rows={lastAv} />
            : <Table dense cols={[{ h: 'Platform', k: 0 }, { h: 'Prompts naming CodePath', f: (r) => `${r[1]} of 14`, num: 1 }]} rows={BASELINE} />}
        </Panel>
      </div>
    </Stage>
  )
}

// ---------------------------------------------------------------- grow: funders, hub sponsors, earnings gap
const usd = (v) => (v >= 1e6 ? `$${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1)}M` : v >= 1e3 ? `$${Math.round(v / 1e3)}K` : `$${Math.round(v)}`)
export function Grow() {
  const [tab, setTab] = useState('funders')
  const fp = D.funder_prospects || [], fm = (D.funder_meta || [])[0], fc = D.funder_current || []
  const hubs = D.hub_summary || [], emp = D.hub_employers || []
  const gap = ALL.filter((s) => !s.p && s.ce > 0 && s.o > 0)
  const gapTop = [...gap].sort((a, b) => b.o * (0.8 + 0.4 * b.gi) - a.o * (0.8 + 0.4 * a.gi)).slice(0, 12)
  return (
    <Stage id="grow" stage="Grow" question="Who to ask for money, who to sign as sponsors, and where the impact is biggest"
      lede="Three public datasets turn the recruiting plan into a business plan: foundations' IRS grant filings (who funds CodePath's peers but not CodePath), live job boards and BLS data (employers hiring near each new hub), and College Scorecard earnings by program (where CS graduates earn least, so CodePath's outcomes add the most).">
      <Tabs label="View" value={tab} onChange={setTab} options={[{ v: 'funders', label: 'Funders to pitch' }, { v: 'sponsors', label: 'Employer sponsors by hub' }, { v: 'impact', label: 'Where impact is biggest' }]} />
      {tab === 'funders' && (fp.length ? (
        <div className="grid two-1 mt">
          <Panel title="Foundations that fund CodePath's peers, but not CodePath" note={`Ranked by link prediction on the funder-to-nonprofit graph (${fm?.method || ''}). From ${fmt.n(fm?.grants)} grants by ${fmt.n(fm?.funders)} funders in IRS e-filed returns (tax years ${fm?.years}).`}>
            <Table dense cols={[{ h: '#', f: (r, i) => i + 1, num: 1 }, { h: 'Foundation', f: (r) => <span><b>{r.funder}</b> <span className="muted">{r.state}</span></span> },
              { h: 'Peers it funds', f: (r) => r.peers_funded }, { h: 'To peers', f: (r) => usd(r.to_peers), num: 1 }, { h: 'Total giving', f: (r) => (r.total_giving ? usd(r.total_giving) : '—'), num: 1 }]}
              rows={fp.slice(0, 20)} />
          </Panel>
          <Panel title="How to read it" note="">
            <ul className="plain">
              <li><b>The pitch writes itself.</b> Each foundation already funds organizations like CodePath. Lead with the peer it funds and what CodePath adds (for-credit courses at 65 institutions).</li>
              <li><b>Why link prediction.</b> Peers that share many of CodePath's funders count more, the same idea as "people you may know."</li>
              <li><b>Only funders that choose their own grantees.</b> Donor-advised funds and giving platforms (Fidelity Charitable, Schwab Charitable, AmazonSmile and the like) pass individual donors' choices through, so there is no one to pitch. They are left out of the ranking.</li>
              {fc.length > 0 && <li><b>Already funding CodePath in the filings:</b> {fc.slice(0, 6).map((r) => r.funder).join(', ')}{fc.length > 6 ? ` and ${fc.length - 6} more` : ''}.</li>}
              <li><b>Coverage:</b> {fm?.by_grantee}.</li>
            </ul>
          </Panel>
        </div>
      ) : <p className="mt">The first scan of IRS grant filings is running on GitHub Actions; results appear here when it finishes.</p>)}
      {tab === 'sponsors' && (
        <div className="mt">
          <Table cols={[{ h: 'Hub (from the Plan section)', f: (r) => <span><b>{r.name}</b> <span className="muted">{r.city}, {r.state}</span></span> },
            { h: 'Metro software jobs', f: (r) => (r.tech_jobs ? fmt.n(r.tech_jobs) : '—'), num: 1 },
            { h: 'Employers hiring interns / new grads within 50 mi', f: (r) => { const e = emp.filter((x) => x.hub === r.name); return e.length ? e.map((x) => `${x.company} (${x.postings})`).join(', ') : <span className="muted">none on the tracked boards yet</span> } }]}
            rows={hubs} />
          <p className="muted small mt">Employers come from the public job boards the skills radar tracks ({(D.remote_employers || []).length} more hire remotely anywhere in the U.S.); the list grows each week. Metro jobs: BLS OEWS. Each row is the start of a regional deal: the colleges, the local employers who could sponsor, and the size of the local talent market.</p>
        </div>
      )}
      {tab === 'impact' && (gap.length ? (
        <div className="grid two mt">
          <Panel title="Targets where CS graduates earn least, weighted by opportunity" note="CS graduates' median earnings (College Scorecard, by program) versus the median for the same credential in the same state.">
            <Table dense cols={[{ h: 'College', f: (r) => <span><b>{r.n}</b>, {r.s}</span> }, { h: 'CS grads earn', f: (r) => usd(r.ce), num: 1 }, { h: 'State norm', f: (r) => usd(r.sm), num: 1 }, { h: 'Gap', f: (r) => (r.cg > 0 ? `−${usd(r.cg)}` : `+${usd(-r.cg)}`), num: 1 }]} rows={gapTop} />
          </Panel>
          <Panel title="Why it matters">
            <ul className="plain">
              <li><b>The funder story.</b> CodePath reports a $95,000 median first-year salary for its graduates. Where a college's CS graduates earn well below that, the lift from CodePath is largest and easiest to show.</li>
              <li><b>The ranking option.</b> The Where section's lists can weight opportunity by this gap (up to 20% more where it's largest).</li>
              <li><b>Coverage.</b> Earnings for {fmt.n(gap.length)} target colleges; small programs are suppressed by the Department of Education and treated as neutral.</li>
            </ul>
          </Panel>
        </div>
      ) : <p className="mt">CS earnings data is loading on the monthly GitHub Actions run; results appear here when it finishes.</p>)}
    </Stage>
  )
}
