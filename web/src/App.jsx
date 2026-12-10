import { useEffect, useState } from 'react'
import D, { metric, find, fmt, ordinal } from './data'
import { Stage, Panel, Bars, Table, Tag, Tabs, CollegeMap, C } from './ui'
import Chat from './Chat'
import { Plan, Why, Monitors, Grow } from './Plan'
import { answer } from './assistant'
import { TARGETS, kitFor, kitsCsv, kitsMarkdown, findTarget } from './outreach'
import hubspotCsv from './files/hubspot_import.csv?raw'
import holdoutCsv from './files/holdout_plan.csv?raw'
import topCsv from './files/top_targets.csv?raw'
import missionCsv from './files/top_targets_mission.csv?raw'
import emailsMd from './files/reminder_emails.md?raw'
import surveyMd from './files/choice_survey.md?raw'

if (typeof window !== 'undefined') window.__ask = answer // lets the test script query the assistant

const NAV = [['context', 'Today'], ['where', 'Where'], ['trust', 'Trust'], ['plan', 'Plan'], ['grow', 'Grow'], ['what', 'Skills'], ['doubts', 'Doubts'], ['kit', 'Outreach'], ['monitors', 'Monitors'], ['ask', 'Ask'], ['ready', 'Downloads']]
const IDS = NAV.map((n) => n[0])
const tests = [...(D.tests || [])].sort((a, b) => b.tests - a.tests)
const passed = tests.reduce((a, t) => a + +t.passed, 0)
const run = tests.reduce((a, t) => a + +t.tests - +t.skipped, 0)
const skipped = tests.reduce((a, t) => a + +t.skipped, 0)

function useActive(ids) {
  const [active, setActive] = useState(null)
  useEffect(() => {
    const obs = new IntersectionObserver((es) => {
      const vis = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
      if (vis[0]) setActive(vis[0].target.id)
    }, { rootMargin: '-20% 0px -65% 0px' })
    ids.forEach((id) => { const el = document.getElementById(id); if (el) obs.observe(el) })
    return () => obs.disconnect()
  }, [ids])
  return active
}

export default function App() {
  const active = useActive(IDS)
  return (
    <>
      <header className="topbar">
        <a className="wordmark" href="#top">CodePath <span>Recruiting Intelligence</span></a>
        <nav aria-label="Sections">
          {NAV.map(([id, label]) => <a key={id} href={`#${id}`} className={active === id ? 'on' : ''}>{label}</a>)}
        </nav>
      </header>
      <main id="top">
        <Hero />
        <Context />
        <Where />
        <Trust />
        <Plan />
        <Grow />
        <What />
        <Doubts />
        <Kit />
        <Monitors />
        <Ask />
        <Ready />
        <footer className="foot">
          <p><b>About the data.</b> Colleges: U.S. Department of Education College Scorecard (Nov 2, 2026 release). Partners: the 15 current CodePath partners named in public sources (14 match a school). Skills: public Greenhouse and Lever job feeds, refreshed every Monday (latest {D.postings?.[0]?.date || 'Nov 26, 2026'}). Doubts: our team's student survey and AI-answer audit. Clips: YouTube captions of 8 CodePath videos. CodePath facts: its 2025 impact report, website, IRS Form 990 filings and partner announcements, each linked where used. No personal data is used anywhere.</p>
          <p>Built by Vihaan Khandelwal, SJSU student consulting, Fall 2026. Code, tests and data: <a href="https://github.com/Vihaankhandelwal/codepath-recruiting-intelligence" target="_blank" rel="noreferrer">github.com/Vihaankhandelwal/codepath-recruiting-intelligence</a></p>
        </footer>
      </main>
    </>
  )
}

function Hero() {
  const rec = find(D.recovery, 'method', 'Fit × size (target list)')
  return (
    <section className="hero">
      <div className="hero-copy">
        <p className="kicker">A recruiting system for CodePath, built by SJSU student consultants</p>
        <h1>Where CodePath should recruit next, and how to win students there.</h1>
        <p className="hero-sub">
          We scored <b>{fmt.n(metric('schools'))}</b> U.S. colleges with computer science programs against CodePath's known partners.
          Hidden from the model, those partners still land at the <b>{rec.median_percentile ? ordinal(rec.median_percentile) : '—'}</b> percentile,
          and <b>{fmt.n(metric('stable_in_top100'))}</b> of the top 100 targets hold their place across 40 refits.
        </p>
        <p className="hero-meta">
          <span><b>{fmt.n(metric('msi_schools'))}</b> minority-serving colleges in scope</span>
          <span><b>{fmt.n((D.hubspot || [{}])[0].schools)}</b> colleges ready to import into HubSpot</span>
          <span><b>{(D.clusters || []).length}</b> metro clusters for regional deals</span>
        </p>
        <p className="hero-cta"><a className="btn" href="#ask">Ask the project a question</a><a className="btn ghost" href="#ready">Download the target list</a></p>
      </div>
      <CollegeMap points={D.map || []} />
    </section>
  )
}

const IMPACT = 'https://www.codepath.org/news/codepath-2025-impact'
function Context() {
  const facts = [
    ['65', 'institutions ran for-credit CodePath cohorts in 2025'],
    ['47%', 'enrollment growth in 2025, while cost per student fell 12%'],
    ['74%', 'of students are low-income, first-generation or from underrepresented groups'],
    ['$95,000', 'median first-year salary of graduates, about $20,000 above peers'],
    ['576', 'Tech Fellows in 36 states'],
    ['100,000', "students: CodePath's goal for the next several years"],
  ]
  return (
    <Stage id="context" stage="CodePath today" question="Colleges are how CodePath reaches its next 100,000 students"
      lede="CodePath's 2026 roadmap calls for deeper integration into colleges and regional networks that link institutions and employers. Maryland became its first statewide partnership, and the Thurgood Marshall College Fund brought the model to 18 HBCUs. The open question is which colleges to bring in next, and that's what this project answers.">
      <div className="facts">
        {facts.map(([v, l]) => (
          <div className="fact" key={l}><span className="fact-v">{v}</span><span className="fact-l">{l}</span></div>
        ))}
      </div>
      <p className="src">Source: <a href={IMPACT} target="_blank" rel="noreferrer">CodePath 2025 impact report, "Alumni Achieve New Milestone: $1 Billion in Economic Impact"</a></p>
    </Stage>
  )
}

const HAS_JOBS = (D.map || []).some((s) => s.tj > 0)
const HAS_GAP = (D.map || []).some((s) => s.ce > 0)
const JOBS = (D.job_meta || [{}])[0].label || 'software developer jobs'
function Where() {
  const [list, setList] = useState('mission')
  const [by, setBy] = useState('opp')
  const jobRows = (D.map || []).filter((s) => !s.p && s.o > 0 && (list === 'all' || s.m || +s.pe >= 0.4))
    .map((s) => ({ name: s.n, state: s.s, opportunity: Math.round(s.o * (0.75 + 0.5 * (s.ji || 0))), fit_score: s.f, fit_low: s.fl, fit_high: s.fh, stable: s.st,
      why: s.jm ? `${s.jm}: ${fmt.n(s.tj)} ${JOBS}${s.jw ? `, software developer median ${fmt.usd(s.jw)}` : ''}` : 'no metro tech job data nearby' }))
    .sort((a, b) => b.opportunity - a.opportunity).slice(0, 12)
  const gapRows = (D.map || []).filter((s) => !s.p && s.o > 0 && (list === 'all' || s.m || +s.pe >= 0.4))
    .map((s) => ({ name: s.n, state: s.s, opportunity: Math.round(s.o * (0.8 + 0.4 * (s.gi ?? 0.5))), fit_score: s.f, fit_low: s.fl, fit_high: s.fh, stable: s.st,
      why: s.ce ? `CS graduates earn ${fmt.usd(s.ce)} vs a state norm of ${fmt.usd(s.sm)}` : 'CS earnings not reported (small program)' }))
    .sort((a, b) => b.opportunity - a.opportunity).slice(0, 12)
  const rows = by === 'gap' && HAS_GAP ? gapRows : by === 'jobs' && HAS_JOBS ? jobRows : (D.targets || []).filter((r) => r.list === list).sort((a, b) => b.opportunity - a.opportunity).slice(0, 12)
  return (
    <Stage id="where" stage="Where to recruit" question="Which colleges should CodePath partner with next?"
      lede={`Each college gets a fit score (how closely it resembles CodePath's current partners) and an opportunity score (fit × estimated CS students). The range is the fit score's spread over 40 refits; stable schools stay in the top 100 in at least 80% of them. The mission list keeps minority-serving colleges and colleges where 40%+ of students get Pell grants.${HAS_JOBS ? ` "+ local jobs" re-weights each college by the ${JOBS.replace(' jobs', '')} employment in its metro area (BLS OEWS), up to 25% either way, so colleges whose graduates can get hired nearby rise.` : ''}`}>
      <div className="grid two">
        <Panel title="Top 12 by opportunity">
          <div className="tab-row">
            <Tabs label="Which list" value={list} onChange={setList} options={[{ v: 'mission', label: 'Mission list' }, { v: 'all', label: 'All colleges' }]} />
            {(HAS_JOBS || HAS_GAP) && <Tabs label="Rank by" value={by} onChange={setBy} options={[{ v: 'opp', label: 'Opportunity' }, ...(HAS_JOBS ? [{ v: 'jobs', label: '+ local jobs' }] : []), ...(HAS_GAP ? [{ v: 'gap', label: '+ earnings gap' }] : [])]} />}
          </div>
          <Bars rows={rows} label={(r) => `${r.name}, ${r.state}`} value={(r) => r.opportunity} text={(r) => fmt.n(r.opportunity)}
            note={(r) => `Fit ${Math.round(r.fit_score)} (range ${Math.round(r.fit_low)}–${Math.round(r.fit_high)}), ${+r.stable ? 'stable' : 'less stable'}. ${r.why}.`} />
        </Panel>
        <div className="stack">
          <Panel title="Metro clusters for a regional deal" note="Three or more top-300 targets within 35 km of each other. Hover a row to see the colleges.">
            <Table dense cols={[{ h: 'Area', k: 'cluster' }, { h: 'Colleges', k: 'schools', num: 1 }, { h: 'MSI', k: 'msi_schools', num: 1 }, { h: 'CS students', f: (r) => fmt.n(r.cs_students), num: 1 }]}
              rows={(D.clusters || []).map((r) => ({ ...r, __title: r.members }))} />
          </Panel>
          <Panel title="By state" note="Opportunity among the top 200 non-partner colleges.">
            <Table dense cols={[{ h: 'State', k: 'state' }, { h: 'Colleges', k: 'schools', num: 1 }, { h: 'CS students', f: (r) => fmt.n(r.cs_students), num: 1 }]} rows={D.states || []} />
          </Panel>
        </div>
      </div>
    </Stage>
  )
}

function Trust() {
  return (
    <Stage id="trust" stage="Why trust it" question="The model finds CodePath's partners without being told who they are"
      lede={`We hid known partners from the model and checked where they landed, over 20 random splits. The fit model beats ranking by size alone, and it earns its place at smaller schools: hidden one at a time, smaller partners rank ${fmt.d1(metric('loo_small_partners_fit_minus_size_pts'))} points higher on fit than on size.`}>
      <div className="grid two">
        <Panel title="Blind test: partners found after the model was built" note="The first model learned from 11 partners. We then found 3 more in public sources. Without ever seeing them, it had already rated them as strong fits. Size alone would have put two of them mid-list.">
          <Table cols={[{ h: 'Partner found later', k: 'partner_found_later' }, { h: 'Fit (0–100)', f: (r) => <b>{fmt.d1(r.fit_score)}</b>, num: 1 }, { h: 'Size percentile', f: (r) => fmt.d1(r.size_percentile), num: 1 }]} rows={D.blind || []} />
        </Panel>
        <Panel title="Where hidden partners land (median percentile of 2,085)">
          <Bars rows={D.recovery || []} label={(r) => r.method} value={(r) => r.median_percentile} max={1} text={(r) => fmt.pct1(r.median_percentile)}
            color={(r) => (r.method === 'Random order' ? C.faint : r.method.startsWith('Fit') ? C.green : C.slate)} />
        </Panel>
      </div>
      <Panel title="Each partner hidden on its own" className="mt">
        <Table dense cols={[{ h: 'Partner', k: 'partner' }, { h: 'Fit percentile', f: (r) => fmt.d1(r.fit_percentile_when_hidden), num: 1 }, { h: 'Size percentile', f: (r) => fmt.d1(r.cs_size_percentile), num: 1 }, { h: 'Fit minus size', f: (r) => fmt.pts(r.fit_minus_size), num: 1 }]} rows={D.loo || []} />
      </Panel>
    </Stage>
  )
}

function What() {
  const roles = (D.roles || []).map((r) => r.role)
  const short = { 'Software engineering (general)': 'Software eng.', 'AI / ML / Data science': 'AI / ML', 'Data / Analytics': 'Data', 'Web / Full-stack': 'Web' }
  const paths = [...new Set((D.coverage || []).map((r) => r.pathway))]
  const cov = (p, role) => (D.coverage || []).find((c) => c.pathway === p && c.role === role)
  const post = D.postings?.[0] || {}
  return (
    <Stage id="what" stage="Skills" question="What employers are hiring early-career engineers for"
      lede={`The share of ${fmt.n(post.postings)} internship and new-grad postings, from ${fmt.n(post.companies)} companies' public job boards (${post.date || 'Nov 26, 2026'}), that ask for each skill, and how much of that demand each CodePath pathway already teaches. These are proof points CodePath can put on its course pages.`}>
      <div className="grid two">
        <Panel title="Skills in early-career postings">
          <Bars rows={[...(D.skills || [])].sort((a, b) => b.share - a.share)} label={(r) => r.skills} value={(r) => r.share} max={1} text={(r) => fmt.pct(r.share)} color={C.ink} />
        </Panel>
        <Panel title="How much each pathway covers" note="Share of each role's top-10 skill demand the pathway teaches. Security, web and mobile rest on 3–8 postings each, so read them loosely.">
          <div className="tscroll">
            <table className="heat">
              <thead><tr><th>Pathway</th>{roles.map((r) => <th key={r} className="num" title={r}>{short[r] || r}</th>)}</tr></thead>
              <tbody>{paths.map((p) => (
                <tr key={p}><td>{p}</td>{roles.map((role) => {
                  const c = cov(p, role); const v = c ? +c.coverage : 0
                  return <td key={role} className="num c" title={c?.covered_skills ? `Covers: ${c.covered_skills}` : ''} style={{ background: v ? `rgba(30,123,92,${0.1 + 0.75 * v})` : 'transparent', color: v > 0.45 ? '#fff' : undefined }}>{v ? fmt.pct(v) : '·'}</td>
                })}</tr>
              ))}</tbody>
            </table>
          </div>
        </Panel>
      </div>
    </Stage>
  )
}

function Doubts() {
  const tag = { good: ['ok', 'good match'], partial: ['warn', 'use with a caption'], miss: ['bad', 'record a new clip'] }
  const usable = (D.doubts || []).filter((r) => r.review === 'good' || r.review === 'partial').length
  return (
    <Stage id="doubts" stage="Doubts & clips" question="What stops students from applying, and the clip that answers it"
      lede={`Each doubt comes from our student survey or our audit of what AI assistants say about CodePath. The clip finder searched 811 one-minute windows of CodePath's own videos for the moment that answers it best, and we reviewed every pick. ${usable} of ${(D.doubts || []).length} doubts already have a usable clip.`}>
      <Panel>
        <Table cols={[
          { h: 'Doubt', f: (r) => <b>{r.doubt}</b> }, { h: 'Evidence', k: 'evidence' },
          { h: 'Best clip', f: (r) => (/^https:\/\//.test(r.link) ? <a href={r.link} target="_blank" rel="noreferrer">{r.video}, {r.start}</a> : `${r.video}, ${r.start}`) },
          { h: 'Review', f: (r) => { const [t, w] = tag[r.review] || ['warn', 'not reviewed']; return <Tag tone={t} title={r.review_note}>{w}</Tag> } },
        ]} rows={D.doubts || []} />
      </Panel>
    </Stage>
  )
}

function Rich({ text }) {
  return String(text).split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : <span key={i}>{p}</span>))
}
function CopyButton({ text, label = 'Copy' }) {
  const [done, setDone] = useState(false)
  const copy = async () => {
    try { await navigator.clipboard.writeText(text) } catch { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove() }
    setDone(true); setTimeout(() => setDone(false), 1600)
  }
  return <button className="btn small ghost" onClick={copy} aria-live="polite">{done ? 'Copied' : label}</button>
}
function Kit() {
  const [name, setName] = useState(TARGETS[0]?.n || '')
  const [q, setQ] = useState('')
  const [tab, setTab] = useState('brief')
  const s = findTarget(name) || TARGETS[0]
  const k = s ? kitFor(s) : null
  const pick = (v) => { const hit = TARGETS.find((t) => t.n.toLowerCase() === v.trim().toLowerCase()); if (hit) { setName(hit.n); setQ('') } else setQ(v) }
  if (!k) return null
  const mail = tab === 'dept' ? k.dept : tab === 'career' ? k.career : null
  return (
    <Stage id="kit" stage="Outreach kit" question="A ready-to-send pitch for every target college"
      lede="Pick any of the 2,071 non-partner colleges. You get a one-page brief and two emails, one to the CS department about a for-credit cohort and one asking the career center to list CodePath (the Week 10 pitch kit). Each one is personalized with that college's numbers, its nearest CodePath partner and its regional cluster. Fill the bracketed fields and send.">
      <div className="kit-pick">
        <label htmlFor="kit-school" className="kit-label">College</label>
        <input id="kit-school" list="kit-list" value={q || name} onChange={(e) => pick(e.target.value)} onFocus={(e) => e.target.select()} autoComplete="off" />
        <datalist id="kit-list">{TARGETS.map((t) => <option key={t.n} value={t.n}>{`#${t.r} · ${t.c}, ${t.s}`}</option>)}</datalist>
        <div className="kit-quick">{TARGETS.slice(0, 5).map((t) => <button key={t.n} className={`chip${t.n === name ? ' on' : ''}`} onClick={() => { setName(t.n); setQ('') }}>#{t.r} {t.n.replace(/-Main Campus$/, '')}</button>)}</div>
      </div>
      <div className="panel kit">
        <Tabs label="Kit part" value={tab} onChange={setTab} options={[{ v: 'brief', label: 'One-page brief' }, { v: 'dept', label: 'Email to the department' }, { v: 'career', label: 'Email to the career center' }]} />
        {tab === 'brief' ? (
          <div className="kit-brief">
            {k.brief.map((l, i) => (l.startsWith('- ') ? null : <p key={i}><Rich text={l} /></p>)).filter(Boolean).slice(0, 2)}
            <ul>{k.brief.filter((l) => l.startsWith('- ')).map((l, i) => <li key={i}><Rich text={l.slice(2)} /></li>)}</ul>
            {k.brief.filter((l) => !l.startsWith('- ')).slice(2).map((l, i) => <p key={i}><Rich text={l} /></p>)}
            <Why s={s} />
            <div className="kit-actions"><CopyButton text={k.brief.join('\n').replace(/\*\*/g, '')} label="Copy brief" /></div>
          </div>
        ) : (
          <div className="kit-mail">
            <p className="kit-meta"><span>To</span>{mail.to}</p>
            <p className="kit-meta"><span>Subject</span>{mail.subject}</p>
            <pre>{mail.body}</pre>
            <div className="kit-actions">
              <CopyButton text={`Subject: ${mail.subject}\n\n${mail.body}`} label="Copy email" />
              <a className="btn small ghost" href={`mailto:?subject=${encodeURIComponent(mail.subject)}&body=${encodeURIComponent(mail.body)}`}>Open in email app</a>
            </div>
          </div>
        )}
      </div>
      <div className="kit-bulk">
        <p>All top 100 at once: the CSV loads into a mail merge or HubSpot sequence, and the document is for reading.</p>
        <button className="btn small" onClick={() => download('codepath_outreach_kits_top100.csv', kitsCsv(100), 'text/csv')}>Download CSV (100 kits)</button>
        <button className="btn small ghost" onClick={() => download('codepath_outreach_kits_top100.md', kitsMarkdown(100), 'text/markdown')}>Download document</button>
      </div>
    </Stage>
  )
}

function Ask() {
  return (
    <Stage id="ask" stage="Ask the project" question="Ask anything about the research"
      lede="This assistant answers only from the project's data, the team's 11 weeks of research (SWOT, survey, SEO and AI-visibility audits, website review, content, email and creator plans) and CodePath's public record, so it can't make things up. It knows all 2,085 colleges and can draft an outreach email to any of them. It runs in your browser, and each answer shows its source.">
      <Chat />
    </Stage>
  )
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a'); a.href = url; a.download = name; document.body.appendChild(a); a.click()
  setTimeout(() => { URL.revokeObjectURL(url); a.remove() }, 500)
}
function Ready() {
  const rows = (t) => Math.max(0, t.trim().split('\n').length - 1)
  const items = [
    ['Outreach kits for the top 100', 'A one-page brief and two personalized emails (CS department, career center) for each top-100 target, as a mail-merge CSV. Pick any single college in the Outreach kit section above.', 'codepath_outreach_kits_top100.csv', kitsCsv(100), 'text/csv'],
    ['HubSpot import file', `${rows(hubspotCsv)} target colleges as HubSpot companies, each with its web domain, fit and opportunity scores, CS students, mission-list flag and a one-line reason to call.`, 'codepath_hubspot_import.csv', hubspotCsv, 'text/csv'],
    ['Top 100 targets', 'The full ranked list with fit range, stability, CS students, Pell share and minority-serving status.', 'codepath_top_100_targets.csv', topCsv, 'text/csv'],
    ['Top 100 mission-list targets', 'The same ranking, keeping only minority-serving colleges and colleges where 40%+ of students get Pell grants.', 'codepath_top_100_mission_targets.csv', missionCsv, 'text/csv'],
    ['Outreach test plan', 'The top targets split into "reach out now" and "hold for one term", balanced by size and minority-serving status, so a term of outreach can be measured honestly.', 'codepath_outreach_test_plan.csv', holdoutCsv, 'text/csv'],
    ['Application reminder emails', "One email per application step, plus a version that answers the time doubt. Uses email-tool placeholders, so it pastes straight into CodePath's sender.", 'codepath_reminder_emails.md', emailsMd, 'text/markdown'],
    ['Student course-choice survey', 'Four versions of 12 questions that measure which course features (hours, credit, certificate, format, interview prep, employer access) win the most applicants. Ready to paste into Google Forms.', 'codepath_course_choice_survey.md', surveyMd, 'text/markdown'],
  ]
  return (
    <Stage id="ready" stage="Ready to use" question="What CodePath can use tomorrow"
      lede={`Everything below is built from the real data on this page and downloads straight from the site. One command reruns the pipeline when the next College Scorecard release comes out, and ${passed} of ${run} automated tests check it${skipped ? ` (${skipped} more run when the full College Scorecard file is present)` : ''}.`}>
      <div className="downloads">
        {items.map(([title, text, file, body, type]) => (
          <div className="dl" key={file}>
            <div><h3>{title}</h3><p>{text}</p></div>
            <button className="btn small" onClick={() => download(file, body, type)}>Download {file.endsWith('.csv') ? 'CSV' : 'file'}</button>
          </div>
        ))}
      </div>
      <div className="grid two mt">
        <Panel title="What would make it sharper" note="None of this is needed to use the files above.">
          <ul className="plain">
            <li><b>CodePath's full partner list.</b> We found 15 partners publicly; CodePath ran for-credit cohorts at 65 institutions in 2025. More partners make every pick sharper.</li>
            <li><b>The video files.</b> The clip cutter turns approved moments into captioned vertical clips once it has CodePath's MP4s.</li>
            <li><b>One term of the outreach test.</b> Running the test plan shows how many students targeted outreach adds.</li>
          </ul>
        </Panel>
        <Panel title="Tests behind this page" note={`${passed} tests across ${tests.length} parts of the pipeline, run with ./run_all.sh and on every push by GitHub Actions.`}>
          <Table dense cols={[{ h: 'Area', k: 'area' }, { h: 'Tests', k: 'tests', num: 1 }, { h: 'Passing', k: 'passed', num: 1 }, ...(skipped ? [{ h: 'Need Scorecard file', k: 'skipped', num: 1 }] : [])]} rows={tests} />
        </Panel>
      </div>
    </Stage>
  )
}
