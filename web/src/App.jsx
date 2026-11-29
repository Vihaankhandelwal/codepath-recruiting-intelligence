import { useEffect, useMemo, useState } from 'react'
import D, { metric, find, fmt, ordinal } from './data'
import { Section, Card, Kpi, Bars, Table, Tag, Lines, Tabs, C } from './ui'

const NAV = [
  ['overview', 'Overview'], ['system', 'The system'], ['where', 'Where to recruit'], ['trust', 'Can you trust it?'],
  ['who', 'Who would apply'], ['what', 'What employers want'], ['doubts', 'Student doubts & clips'],
  ['how', 'Reminders & A/B tests'], ['uplift', 'Who to remind'], ['website', 'Website that learns'],
  ['credit', 'Channel credit'], ['mmm', 'Where the next $ goes'], ['keep', 'Keep them'], ['prove', 'Prove it'],
  ['plan', 'Plan for it'], ['quality', 'Testing'], ['needs', 'What we need'],
]

function useActive(ids) {
  const [active, setActive] = useState(ids[0])
  useEffect(() => {
    const obs = new IntersectionObserver((es) => {
      const vis = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
      if (vis[0]) setActive(vis[0].target.id)
    }, { rootMargin: '-15% 0px -70% 0px' })
    ids.forEach((id) => { const el = document.getElementById(id); if (el) obs.observe(el) })
    return () => obs.disconnect()
  }, [ids])
  return active
}

export default function App() {
  const ids = useMemo(() => NAV.map((n) => n[0]), [])
  const active = useActive(ids)
  const [menu, setMenu] = useState(false)
  const testsPassed = (D.tests || []).reduce((a, t) => a + +t.passed, 0)
  const testsRun = (D.tests || []).reduce((a, t) => a + +t.tests - +t.skipped, 0)
  return (
    <div className="layout">
      <aside className={`nav ${menu ? 'open' : ''}`}>
        <div className="brand"><span className="dot" />CodePath Recruiting Intelligence</div>
        <nav>
          {NAV.map(([id, label]) => (
            <a key={id} href={`#${id}`} className={active === id ? 'on' : ''} onClick={() => setMenu(false)}>{label}</a>
          ))}
        </nav>
        <div className="nav-foot">SJSU student consulting · Fall 2026</div>
      </aside>
      <button className="menu-btn" onClick={() => setMenu(!menu)} aria-label="Menu">☰</button>
      <main>
        <Hero passed={testsPassed} run={testsRun} />
        <System />
        <Where />
        <Trust />
        <Who />
        <What />
        <Doubts />
        <How />
        <Uplift />
        <Website />
        <Credit />
        <Mmm />
        <Keep />
        <Prove />
        <PlanIt />
        <Quality passed={testsPassed} run={testsRun} />
        <Needs />
        <footer>
          <p><b>About the data.</b> Campus targeting uses the U.S. Department of Education's College Scorecard (Nov 2, 2026 release) and the 15 current CodePath partners named in public sources (14 match a school). Skills come from public Greenhouse and Lever job feeds (Nov 26, 2026). Clips come from YouTube captions of 8 CodePath videos. Every section marked <span className="demo inline">simulated</span> runs on synthetic data where the right answer is known: it shows the tool finds that answer, not how CodePath's funnel, channels, students or outcomes actually perform. No personal data is used anywhere.</p>
          <p>Code, tests and data: github.com/Vihaankhandelwal/codepath-recruiting-intelligence</p>
        </footer>
      </main>
    </div>
  )
}

function Hero({ passed, run }) {
  const rec = find(D.recovery, 'method', 'Fit × size (target list)')
  return (
    <header id="overview" className="hero">
      <div className="hero-in">
        <div className="eyebrow light">SJSU Student Consulting · Fall 2026</div>
        <h1>CodePath Recruiting Intelligence</h1>
        <p className="hero-sub">One system for the whole recruiting loop: where to recruit, who would apply, what to say, how to reach them, what worked, who to keep, and what CodePath causes.</p>
        <p className="hero-take">
          When known CodePath partners are hidden from the model, the target list still ranks them at the <b>{rec.median_percentile ? ordinal(rec.median_percentile) : '—'}</b> percentile of {fmt.n(metric('schools'))} colleges, and <b>{fmt.n(metric('stable_in_top100'))}</b> of the top 100 targets hold their place across 40 refits.
        </p>
        <div className="kpis">
          <Kpi value={fmt.n(metric('schools'))} label="U.S. colleges with CS programs scored" />
          <Kpi value={fmt.n(metric('msi_schools'))} label="of them minority-serving" />
          <Kpi value={fmt.n((D.hubspot || [{}])[0].schools)} label="schools in the HubSpot import file" />
          <Kpi value={`${passed}/${run}`} label="automated tests passing" />
        </div>
      </div>
    </header>
  )
}

function System() {
  const rows = [
    ['Where', 'Campus Opportunity Engine', 'Which colleges to partner with next?', 'Positive-unlabeled learning, empirical-Bayes shrinkage, metro clustering', ['ok', 'real data']],
    ['Who', 'Student Choice Simulator', 'Which course changes win the most applicants?', 'Choice-based conjoint, hierarchical Bayesian logit', ['warn', 'survey ready']],
    ['What', 'Skills Radar', 'What do employers ask for, and what is rising?', 'Job-feed collection, skill tagging, change-point detection', ['ok', 'real data']],
    ['What', 'Question-Matched Clip Engine', 'Which video moments answer doubts, and which convert?', 'Hybrid retrieval, 9:16 auto-framing, Thompson-sampling bandit', ['ok', 'real transcripts']],
    ['How', 'Reminder planner + A/B kit', 'Who gets which reminder today, and did the new email win?', 'Rules engine, hashed assignment, z-test + Bayesian readout', ['warn', 'needs CodePath data']],
    ['How', 'Uplift-targeted reminders', 'Whom does a reminder actually help?', 'T-/X-learners, Qini curves, off-policy evaluation', ['warn', 'needs a pilot']],
    ['How', 'Adaptive Website Engine', 'Which message should each visitor see?', 'Contextual Thompson sampling, logged propensities, live API', ['warn', 'needs web team']],
    ['Did it work', 'Attribution, mix model, regional tests', 'What does each channel add; where should the next $ go?', 'Markov + exposure models, adstock/saturation MMM, synthetic control', ['warn', 'needs CodePath data']],
    ['Keep', 'Course Completion Early Warning', 'Who is about to stop, and what keeps them?', 'Discrete-time survival model, randomized support test', ['warn', 'needs CodePath data']],
    ['Prove · Plan', 'Impact Evaluation + Demand Forecast', 'What does CodePath cause; how many seats next term?', 'Propensity matching, E-values; hierarchical forecast', ['warn', 'needs CodePath data']],
  ]
  return (
    <Section id="system" eyebrow="The system" title="Ten tools, one recruiting loop"
      lede="Every project from our proposals is built and tested. Tools marked real data already run on public data. The others are ready for CodePath's exports (templates and input checks included); until then each is shown on simulated data where the right answer is known.">
      <Card>
        <Table cols={[
          { h: 'Stage', k: 0 }, { h: 'Tool', f: (r) => <b>{r[1]}</b> }, { h: 'Question it answers', k: 2 },
          { h: 'Method', k: 3 }, { h: 'Data', f: (r) => <Tag tone={r[4][0]}>{r[4][1]}</Tag> },
        ]} rows={rows} />
      </Card>
    </Section>
  )
}

function Where() {
  const [list, setList] = useState('mission')
  const rows = (D.targets || []).filter((r) => r.list === list).sort((a, b) => b.opportunity - a.opportunity).slice(0, 12)
  return (
    <Section id="where" eyebrow="01 · Where" title="Campuses to approach next"
      lede="Opportunity = fit × estimated CS students. Fit is learned from CodePath's known partners. The range is the 10th–90th percentile of the fit score over 40 refits; stable means the school stays in the top 100 in at least 80% of them. The mission list keeps minority-serving schools and schools where 40%+ of students get Pell grants.">
      <div className="grid two">
        <Card title="Top 12 by opportunity">
          <Tabs value={list} onChange={setList} options={[{ v: 'mission', label: 'Mission list' }, { v: 'all', label: 'All schools' }]} />
          <Bars rows={rows} label={(r) => `${r.name}, ${r.state}`} value={(r) => r.opportunity} text={(r) => fmt.n(r.opportunity)}
            note={(r) => `fit ${Math.round(r.fit_score)} (range ${Math.round(r.fit_low)}–${Math.round(r.fit_high)}) · ${+r.stable ? 'stable' : 'less stable'} · ${r.why}`} />
        </Card>
        <div className="stack">
          <Card title="Metro clusters for a regional deal" sub="Groups of 3+ top-300 schools within 35 km of each other.">
            <Table dense cols={[{ h: 'Area', k: 'cluster' }, { h: 'Schools', k: 'schools', num: 1 }, { h: 'MSI', k: 'msi_schools', num: 1 }, { h: 'CS students', f: (r) => fmt.n(r.cs_students), num: 1 }]}
              rows={(D.clusters || []).map((r) => ({ ...r, __title: r.members }))} />
          </Card>
          <Card title="By state" sub="Opportunity among the top 200 non-partner schools.">
            <Table dense cols={[{ h: 'State', k: 'state' }, { h: 'Schools', k: 'schools', num: 1 }, { h: 'CS students', f: (r) => fmt.n(r.cs_students), num: 1 }]} rows={D.states || []} />
          </Card>
        </div>
      </div>
    </Section>
  )
}

function Trust() {
  return (
    <Section id="trust" eyebrow="01 · Where — model check" title="How far to trust the campus ranking"
      lede={`Known partners are hidden from training and the test checks where they land, over 20 random splits. With 14 partners, the fit model beats ranking by size alone, and it earns its place at smaller schools: hidden one at a time, smaller partners rank ${fmt.d1(metric('loo_small_partners_fit_minus_size_pts'))} points higher on fit than on size.`}>
      <div className="grid two">
        <Card title="Where hidden partners land (median percentile)">
          <Bars rows={D.recovery || []} label={(r) => r.method} value={(r) => r.median_percentile} max={1} text={(r) => fmt.pct1(r.median_percentile)}
            color={(r) => (r.method === 'Random order' ? C.muted : C.mint)} />
        </Card>
        <Card title="Blind test: partners the model had never seen" sub="Trained only on the original 11 partners, before these 3 were found. Size alone would have put two of them mid-list.">
          <Table cols={[{ h: 'Partner found later', k: 'partner_found_later' }, { h: 'Fit (0–100)', f: (r) => fmt.d1(r.fit_score), num: 1 }, { h: 'Size pct.', f: (r) => fmt.d1(r.size_percentile), num: 1 }, { h: 'Gain', f: (r) => fmt.pts(r.fit_minus_size), num: 1 }]} rows={D.blind || []} />
        </Card>
      </div>
      <Card title="Each partner hidden on its own" className="mt">
        <Table dense cols={[{ h: 'Partner', k: 'partner' }, { h: 'Fit percentile', f: (r) => fmt.d1(r.fit_percentile_when_hidden), num: 1 }, { h: 'Size percentile', f: (r) => fmt.d1(r.cs_size_percentile), num: 1 }, { h: 'Gain', f: (r) => fmt.pts(r.fit_minus_size), num: 1 }]} rows={D.loo || []} />
      </Card>
    </Section>
  )
}

const BASE = { hours: 8, credit: 0, cert: 1, format: 'live', start: 'fall', prep: 0, employer: 'showcase' }
const xOf = (v) => [+v.hours, +v.credit, +v.cert, v.format === 'self' ? 1 : 0, v.format === 'hybrid' ? 1 : 0, v.start === 'spring' ? 1 : 0,
  v.start === 'summer' ? 1 : 0, +v.prep, v.employer === 'showcase' ? 1 : 0, v.employer === 'interview' ? 1 : 0]
const share = (rows, x) => rows.reduce((a, s) => { let u = -s.b10; for (let i = 0; i < 10; i++) u += x[i] * s[`b${i}`]; return a + 1 / (1 + Math.exp(-u)) }, 0) / Math.max(rows.length, 1)

function Who() {
  const [v, setV] = useState(BASE)
  const S = D.choice_students || []
  const groups = [['All students', S], ['Community college', S.filter((s) => +s.cc === 1)], ['Four-year', S.filter((s) => +s.cc === 0)], ['First-generation', S.filter((s) => +s.fg === 1)]]
  const sel = (k, opts, label) => (
    <label className="field">{label}
      <select value={v[k]} onChange={(e) => setV({ ...v, [k]: e.target.value })}>{opts.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</select>
    </label>
  )
  const corr = find(D.choice_recovery, 'check', 'corr(estimated, true) population means').value
  return (
    <Section id="who" eyebrow="01 · Who would apply" title="Student Choice Simulator" demo="simulated students"
      lede={`Students pick between pairs of possible CodePath courses (or neither). A hierarchical Bayesian model turns their choices into what each feature is worth to each student. The survey (4 versions × 12 questions) is ready to field. Here, 400 simulated students with preferences we set, anchored to our Fall survey; the model recovers them (correlation ${fmt.d2(corr)}).`}>
      <div className="grid two">
        <Card title="Try a course design" sub="Share of students who would apply, versus the assumed current course (8 hrs a week, certificate, live online, employer showcase).">
          <div className="fields">
            {sel('hours', [[3, '3'], [5, '5'], [8, '8'], [10, '10']], 'Weekly hours')}
            {sel('credit', [[0, 'No'], [1, 'Yes']], 'College credit')}
            {sel('cert', [[0, 'No'], [1, 'Yes']], 'Certificate')}
            {sel('format', [['live', 'Live online'], ['self', 'Self-paced'], ['hybrid', 'Hybrid']], 'Format')}
            {sel('start', [['fall', 'Fall'], ['spring', 'Spring'], ['summer', 'Summer']], 'Start')}
            {sel('prep', [[0, 'No'], [1, 'Yes']], 'Interview prep')}
            {sel('employer', [['none', 'None'], ['showcase', 'Showcase'], ['interview', 'Guaranteed interview']], 'Employer access')}
          </div>
          <div className="sim">
            {groups.map(([name, rows]) => {
              const a = share(rows, xOf(v)), b = share(rows, xOf(BASE)), d = 100 * (a - b)
              return (
                <div className="sim-row" key={name}>
                  <span>{name}</span><b>{fmt.pct(a)}</b>
                  <span className={`chg ${d > 0.5 ? 'up' : d < -0.5 ? 'down' : ''}`}>{d >= 0 ? '+' : ''}{d.toFixed(0)} pts</span>
                </div>
              )
            })}
          </div>
          <button className="link-btn" onClick={() => setV(BASE)}>Reset to current course</button>
        </Card>
        <Card title="What each feature is worth, in weekly hours" sub="How many more hours a week students would accept to get it. Hover for the 90% interval.">
          <Bars rows={(D.choice_tradeoffs || []).filter((r) => +r.worth_hours_per_week > 0)} label={(r) => r.feature} value={(r) => r.worth_hours_per_week}
            max={Math.max(...(D.choice_tradeoffs || []).map((r) => +r.high90))} text={(r) => `${fmt.d1(r.worth_hours_per_week)} h`} note={(r) => `90% interval ${r.low90}–${r.high90} hours a week`} />
          <h4 className="mt">What matters most to students</h4>
          <Bars rows={D.choice_importance || []} label={(r) => r.attribute} value={(r) => r.importance} text={(r) => fmt.pct(r.importance)} color={C.blue} />
        </Card>
      </div>
    </Section>
  )
}

function What() {
  const roles = (D.roles || []).map((r) => r.role)
  const short = { 'Software engineering (general)': 'Software eng.', 'AI / ML / Data science': 'AI / ML', 'Data / Analytics': 'Data', 'Web / Full-stack': 'Web' }
  const paths = [...new Set((D.coverage || []).map((r) => r.pathway))]
  const cov = (p, role) => (D.coverage || []).find((c) => c.pathway === p && c.role === role)
  const post = D.postings?.[0] || {}
  return (
    <Section id="what" eyebrow="02 · What" title="What employers ask early-career hires for"
      lede={`Share of ${fmt.n(post.postings)} internship and new-grad tech postings from ${fmt.n(post.companies)} companies that mention each skill (public job feeds, Nov 26, 2026).`}>
      <div className="grid two">
        <Card title="Skills in early-career postings">
          <Bars rows={[...(D.skills || [])].sort((a, b) => b.share - a.share)} label={(r) => r.skills} value={(r) => r.share} max={1} text={(r) => fmt.pct(r.share)} color={C.blue} />
        </Card>
        <Card title="How well each CodePath pathway covers it" sub="Share of each role's top-10 skill demand the pathway teaches. Security, web and mobile rest on 3–8 postings each, so read them loosely.">
          <div className="tscroll">
            <table className="heat">
              <thead><tr><th>Pathway</th>{roles.map((r) => <th key={r} className="num" title={r}>{short[r] || r}</th>)}</tr></thead>
              <tbody>{paths.map((p) => (
                <tr key={p}><td>{p}</td>{roles.map((role) => {
                  const c = cov(p, role); const v = c ? +c.coverage : 0
                  return <td key={role} className="num c" title={c?.covered_skills ? `Covers: ${c.covered_skills}` : ''} style={{ background: v ? `rgba(63,168,120,${0.12 + 0.7 * v})` : 'transparent' }}>{v ? fmt.pct(v) : '·'}</td>
                })}</tr>
              ))}</tbody>
            </table>
          </div>
        </Card>
      </div>
      <Card title="Skill shifts detected" sub="The radar saves a weekly snapshot and flags sudden jumps in a skill's share (binary segmentation). Shown on 26 simulated weeks with planted jumps; it found each one." className="mt">
        <span className="demo">simulated weeks</span>
        <Table cols={[{ h: 'Skill', k: 'skill' }, { h: 'Since', k: 'last_change_date' }, { h: 'Before', f: (r) => fmt.pct(r.share_before), num: 1 }, { h: 'After', f: (r) => fmt.pct(r.share_after), num: 1 }, { h: 'Direction', f: (r) => <Tag tone={r.direction === 'rising' ? 'ok' : 'warn'}>{r.direction}</Tag> }]} rows={D.skill_trends || []} />
      </Card>
    </Section>
  )
}

function Doubts() {
  const tag = { good: ['ok', 'good'], partial: ['warn', 'partial: add caption'], miss: ['bad', 'record a new clip'] }
  return (
    <Section id="doubts" eyebrow="02 · What — student doubts" title="Which doubts to answer, and the clip that answers each"
      lede="Each doubt comes from our student survey or AI-answer audit. The clip is the best one-minute moment in CodePath's own videos (8 videos, 811 windows). Approved clips are cut to 9:16 with captions and a tracked link; a person approves every clip.">
      <Card>
        <Table cols={[
          { h: 'Doubt', f: (r) => <b>{r.doubt}</b> }, { h: 'Evidence', k: 'evidence' }, { h: 'Answered by', k: 'answered_by' },
          { h: 'Best clip', f: (r) => (/^https:\/\//.test(r.link) ? <a href={r.link} target="_blank" rel="noreferrer">{r.video} @ {r.start}</a> : `${r.video} @ ${r.start}`) },
          { h: 'Match', f: (r) => { const [t, w] = tag[r.review] || ['warn', 'not reviewed']; return <Tag tone={t} title={r.review_note}>{w}</Tag> } },
        ]} rows={D.doubts || []} />
      </Card>
      <div className="grid two mt">
        <Card title="Promotion by bandit vs. equal" sub="Each week a Thompson-sampling bandit moves promotion toward the clips that bring sign-ups.">
          <span className="demo">simulated 10 weeks</span>
          <div className="kpis small"><Kpi value={`+${fmt.n(find(D.clip_bandit, 'policy', 'Bandit (Thompson sampling)').extra_signups_vs_equal)}`} label="extra sign-ups, same views" /></div>
          <Bars rows={D.clip_bandit || []} label={(r) => r.policy} value={(r) => r.signups_per_1000_views} text={(r) => fmt.d2(r.signups_per_1000_views)} color={(r) => (r.policy.startsWith('Bandit') ? C.mint : C.muted)} />
        </Card>
        <Card title="Sign-ups per 1,000 views, by doubt answered">
          <span className="demo">simulated</span>
          <Bars rows={D.clip_doubts || []} label={(r) => r.doubt_id.replace(/_/g, ' ')} value={(r) => r.signups_per_1000_views} text={(r) => fmt.d2(r.signups_per_1000_views)} color={C.blue} note={(r) => `${fmt.pct(r.prob_best_doubt)} chance this doubt converts best`} />
        </Card>
      </div>
    </Section>
  )
}

function How() {
  const kit = D.p3_kit?.[0] || {}; const ro = D.p3_readout?.[0] || {}
  return (
    <Section id="how" eyebrow="03 · How" title="Reminders and A/B tests" demo="demo data"
      lede="Reminders follow where each applicant stopped: at most one every 2 days and 5 per term, none to anyone who unsubscribed or enrolled. Test groups come from a hash of the applicant ID, so a rerun never moves anyone. Ready-to-send emails exist for every rule.">
      <div className="grid three">
        <Card title="Funnel (4,000 synthetic applicants)">
          <Bars rows={D.p3_funnel || []} label={(r) => r.stage} value={(r) => r.applicants} text={(r) => fmt.n(r.applicants)} />
        </Card>
        <Card title="Today's reminders by rule">
          <Bars rows={D.p3_reminders || []} label={(r) => r.rule_id.replace(/_/g, ' ')} value={(r) => r.reminders} text={(r) => fmt.n(r.reminders)} color={C.blue} />
        </Card>
        <Card title="Is the test kit honest?">
          <div className="kpis small">
            <Kpi value={fmt.pct1(kit.false_alarm_rate)} label="false alarms when nothing changed (target 5%)" />
            <Kpi value={fmt.pct(kit.power)} label="real lifts caught (target 80%)" />
            <Kpi value={fmt.n(kit.per_group)} label="applicants per group for +5 pts" />
          </div>
          <p className="sub">Sample readout: {fmt.pts(ro.lift_pts)} pts (95% CI {ro.ci95_low_pts} to {ro.ci95_high_pts}), p {ro.p_value} → <b>{ro.call}</b></p>
        </Card>
      </div>
    </Section>
  )
}

function Uplift() {
  const seg = (s) => find(D.uplift_segments, 'segment', s).share
  return (
    <Section id="uplift" eyebrow="03 · How — who to remind" title="Uplift-targeted reminders" demo="simulated pilot"
      lede={`A one-cycle randomized pilot (no reminder / general / targeted) lets uplift models estimate whom each reminder helps. In 20,000 simulated applicants, ${fmt.pct(seg('Persuadable'))} are helped by a reminder and ${fmt.pct(seg('Sleeping dog (a reminder hurts)'))} are put off by one more email. Finish rates are estimated from the pilot (doubly robust), shown beside the simulation's true value.`}>
      <Card>
        <Table rowClass={(r) => (r.recommended ? 'pick' : '')} cols={[
          { h: 'Policy', k: 'policy' }, { h: 'Reminders per 1,000', f: (r) => fmt.n(r.reminders_sent_per_1000), num: 1 },
          { h: 'Finish rate (est.)', f: (r) => fmt.pct1(r.finish_rate_dr), num: 1 }, { h: '95% CI', f: (r) => `${fmt.pct1(r.ci95_low)}–${fmt.pct1(r.ci95_high)}`, num: 1 },
          { h: 'True', f: (r) => fmt.pct1(r.finish_rate_true), num: 1 }, { h: 'Extra finishers / 1,000 reminders', f: (r) => fmt.n(r.extra_finishers_per_1000_reminders), num: 1 },
        ]} rows={D.uplift_policies || []} />
        <p className="sub mt">Bold row: the policy the tool would recommend. Targeting by predicted lift sends fewer reminders and gets more finishers per reminder than reminding everyone, or reminding the most at-risk half.</p>
      </Card>
    </Section>
  )
}

function Website() {
  const b = find(D.web_policies, 'policy', 'Adaptive engine (bandit)')
  const learned = (D.web_learned || []).map((r) => ({ ...r, source: r.source.replace(/_/g, ' '), phase: r.phase.replace(/_/g, ' ') }))
  return (
    <Section id="website" eyebrow="03 · How — what the site says" title="Adaptive Website Engine" demo="simulated traffic"
      lede={`The page asks a small server which headline to show, using only traffic source, device and application phase (no cookies, no personal data, 300 ms fallback to the default). 10% of visits stay random so results can always be measured. Over 45 simulated days the engine made ${fmt.n(b.lift_vs_static_pct)}% more apply starts than the static page. Most of the gain comes after applications close, when it switches to the waitlist message on its own.`}>
      <div className="grid two">
        <Card title="Daily apply-start rate">
          <Lines data={D.web_daily || []} x="day" xLabel="Day" yFmt={(v) => fmt.pct1(v)} series={[
            { k: 'static', name: 'Static page', color: C.muted }, { k: 'ab_test', name: 'A/B test, then winner', color: C.blue }, { k: 'bandit', name: 'Adaptive engine', color: C.mint, width: 3 }]} />
        </Card>
        <Card title="What it learned to show (mobile visitors)">
          <Table dense cols={[{ h: 'Came from', k: 'source' }, { h: 'Applications', k: 'phase' }, { h: 'Headline shown', k: 'message' }]} rows={learned} />
        </Card>
      </div>
    </Section>
  )
}

function Credit() {
  const chk = D.p4_check?.[0] || {}; const ho = D.p4_holdout?.[0] || {}
  return (
    <Section id="credit" eyebrow="04 · Did it work" title="What each channel adds" demo="demo data"
      lede={`6,000 synthetic journeys where each channel's true effect is known. Markov and last-touch credit follow reach; the exposure model follows what a channel changes. Rank match with the truth: exposure model ${fmt.d2(chk.rank_corr_exposure_vs_truth)}, Markov ${fmt.d2(chk.rank_corr_markov_vs_truth)}.`}>
      <div className="grid two">
        <Card title="Share of enrollments credited to each channel">
          <Table cols={[{ h: 'Channel', f: (r) => r.channel.replace(/_/g, ' ') }, { h: 'True', f: (r) => fmt.pct(r.true_share), num: 1 }, { h: 'Exposure model', f: (r) => fmt.pct(r.exposure_share), num: 1 }, { h: 'Markov', f: (r) => fmt.pct(r.markov_share), num: 1 }, { h: 'Last-touch', f: (r) => fmt.n(r.last_touch_enrollments), num: 1 }]} rows={D.p4_attr || []} />
        </Card>
        <Card title="School holdout test" sub="Half the schools, split within size groups, skip one channel for a term. True lift in the demo: 1.2 enrollments per 100 CS students.">
          <div className="kpis small">
            <Kpi value={fmt.d2(ho.lift)} label="estimated lift per 100 CS students" />
            <Kpi value={`${fmt.d2(ho.ci90_low)}–${fmt.d2(ho.ci90_high)}`} label="90% interval" />
            <Kpi value={ho.p_value_text} label="p-value (permutation test)" />
          </div>
        </Card>
      </div>
      <div className="grid two mt">
        <Card title="Ready-to-run holdout plan (real schools)" sub="The top 100 target schools, split 50/50 within each size and minority-serving group with a fixed seed.">
          <Table dense cols={[{ h: 'Group', k: 'stratum' }, { h: 'Treat', k: 'treat', num: 1 }, { h: 'Holdout', k: 'holdout', num: 1 }]} rows={D.holdout_plan || []} />
        </Card>
        <Card title="Chance of detecting a lift of 1 per 100 CS students" sub="By schools per arm and how much schools vary (an assumption until one term of data exists).">
          <Table dense cols={[{ h: 'Schools per arm', k: 'schools_per_arm', num: 1 }, { h: 'School spread', f: (r) => fmt.d1(r.school_sd), num: 1 }, { h: 'Power', f: (r) => fmt.pct(r.power), num: 1 }]} rows={D.holdout_power || []} />
        </Card>
      </div>
    </Section>
  )
}

function Mmm() {
  const g = D.mmm_geo?.[0] || {}; const ck = D.mmm_check?.[0] || {}; const ps = D.mmm_plan_summary?.[0] || {}
  return (
    <Section id="mmm" eyebrow="04 · Did it work — where the next $ goes" title="Outreach mix model, checked by a regional experiment" demo="simulated regions"
      lede={`24 simulated regions × 104 weeks, where info sessions get scheduled when interest is already high, so weekly data alone over-credits them. A randomized regional test measured ${fmt.n(g.measured_lift)} extra applications (true: ${fmt.n(g.true_lift)}; the model alone said ${fmt.n(g.uncalibrated_model_lift)}). Feeding the test back in cut the model's channel error from ${fmt.d1(ck.mean_abs_error_pts_uncalibrated)} to ${fmt.d1(ck.mean_abs_error_pts_calibrated)} points.`}>
      <div className="grid two">
        <Card title="Treated regions vs. their synthetic control" sub="Shaded: the 12 test weeks. The gap is the measured lift.">
          <Lines data={(D.mmm_geo_gap || []).filter((r) => r.week >= 40).map((r) => ({ ...r, treated: Math.round(r.treated), synthetic: Math.round(r.synthetic) }))} x="week" xLabel="Week"
            yFmt={(v) => fmt.n(v)} shade={[80, 80 + (+g.weeks || 12) - 1]} series={[{ k: 'treated', name: 'Treated regions', color: C.mint, width: 3 }, { k: 'synthetic', name: 'Synthetic control', color: C.muted }]} />
          <div className="kpis small">
            <Kpi value={fmt.n(g.measured_lift)} label={`measured lift (90% CI ${fmt.n(g.ci90_low)}–${fmt.n(g.ci90_high)})`} />
            <Kpi value={+g.p_value < 0.01 ? '< 0.01' : fmt.d2(g.p_value)} label="p-value (placebo test)" />
          </div>
        </Card>
        <Card title="Share of applications each channel adds">
          <Table cols={[{ h: 'Channel', k: 'label' }, { h: 'True', f: (r) => fmt.pct1(r.share_true), num: 1 }, { h: 'Model', f: (r) => fmt.pct1(r.share_uncalibrated), num: 1 }, { h: 'Calibrated', f: (r) => fmt.pct1(r.share), num: 1 }, { h: '90% range', f: (r) => `${fmt.pct1(r.low90)}–${fmt.pct1(r.high90)}`, num: 1 }]} rows={D.mmm_contrib || []} />
        </Card>
      </div>
      <Card className="mt" title={`Same budget, better split: +${fmt.n(ps.gain_pct)}% applications (90% range ${fmt.n(ps.gain_pct_low90)}–${fmt.n(ps.gain_pct_high90)}%)`}
        sub="Unit costs are placeholders for CodePath to set. The planner never goes beyond 3× what has been tried.">
        <Table cols={[{ h: 'Channel', k: 'label' }, { h: 'Weekly spend now', f: (r) => fmt.usd(r.current_spend), num: 1 }, { h: 'Recommended', f: (r) => fmt.usd(r.recommended_spend), num: 1 }, { h: 'Apps per extra $100', f: (r) => fmt.d2(r.marginal_apps_per_100_dollars), num: 1 }]} rows={D.mmm_plan || []} />
      </Card>
    </Section>
  )
}

function Keep() {
  const c = D.ew_check?.[0] || {}
  return (
    <Section id="keep" eyebrow="05 · Keep them" title="Course Completion Early Warning" demo="simulated cohorts"
      lede={`Trained on one simulated cohort and checked on another. Flagging the riskiest 10% each week catches ${fmt.pct(c.share_of_dropouts_in_top10pct_flagged)} of next week's dropouts (AUC ${fmt.d2(c.auc_next_week_dropout)}). A randomized support test shows what keeps flagged students in.`}>
      <div className="grid three">
        <Card title="Share who stop after each week">
          <Bars rows={(D.ew_hazard || []).filter((r) => r.week < 10)} label={(r) => `Week ${r.week}`} value={(r) => r.dropout_rate_next_week} text={(r) => fmt.pct1(r.dropout_rate_next_week)}
            color={(r) => (r.week === 3 || r.week === 4 ? C.mint : C.muted)} />
        </Card>
        <Card title="Still enrolled at week 6, flagged students">
          <Table dense cols={[{ h: 'Support', f: (r) => r.support.replace(/_/g, ' ') }, { h: 'Still in', f: (r) => fmt.pct(r.still_enrolled_week6), num: 1 }, { h: 'vs. none (pts)', f: (r) => fmt.pts(r.vs_nothing_pts), num: 1 }, { h: '95% CI', f: (r) => `${fmt.pts(r.ci95_low_pts)} to ${fmt.pts(r.ci95_high_pts)}`, num: 1 }]} rows={D.ew_support || []} />
        </Card>
        <Card title="Week-3 risk list (sample)">
          <Table dense cols={[{ h: 'Student (hashed)', k: 'student_id' }, { h: 'Risk', f: (r) => fmt.pct(r.risk_next_week), num: 1 }, { h: 'Why', k: 'why' }]} rows={D.ew_risk || []} />
        </Card>
      </div>
    </Section>
  )
}

function Prove() {
  const money = (r, v) => (r.outcome.startsWith('First') ? fmt.usd(v) : `${fmt.pts(v)} pts`)
  return (
    <Section id="prove" eyebrow="06 · Prove it" title="Impact evaluation: what CodePath itself adds" demo="simulated outcomes"
      lede="Participants are matched with similar non-participants on what was known before they applied. In the simulation the true effect is +12 points on internships. Comparing with waitlisted applicants recovers it; comparing with students who never applied overstates it, because motivation can't be matched. So we recommend the waitlist comparison. A methods note for funders is written automatically.">
      <div className="grid two">
        <Card title="Effect estimates by comparison group">
          <Table cols={[{ h: 'Compared with', k: 'comparison_group' }, { h: 'Outcome', k: 'outcome' }, { h: 'Raw gap', f: (r) => money(r, r.naive_difference), num: 1 }, { h: 'Matched effect', f: (r) => <b>{money(r, r.matched_effect)}</b>, num: 1 }, { h: 'True', f: (r) => money(r, r.true_effect), num: 1 }]} rows={D.impact_design || []} />
        </Card>
        <Card title="Matching balance" sub="Standardized difference between groups; under 0.1 is balanced.">
          <Table dense cols={[{ h: 'Covariate', k: 'covariate' }, { h: 'Before', f: (r) => fmt.d2(r.smd_before), num: 1 }, { h: 'After', f: (r) => fmt.d2(r.smd_after), num: 1 }]} rows={D.impact_balance || []} />
        </Card>
      </div>
    </Section>
  )
}

function PlanIt() {
  const bt = find(D.fc_backtest, 'level', 'Course')
  const hist = (D.fc_history || []).map((r) => ({ term: r.term, history: r.applications }))
  const tot = (D.fc_forecast || []).filter((r) => r.level === 'Total').map((r) => ({ term: r.term, forecast: Math.round(r.likely), low: Math.round(r.low80), high: Math.round(r.high80) }))
  const series = [...hist, ...(hist.length ? [{ term: hist[hist.length - 1].term, forecast: hist[hist.length - 1].history }] : []), ...tot]
  const merged = Object.values(series.reduce((a, r) => ({ ...a, [r.term]: { ...(a[r.term] || {}), ...r } }), {}))
  return (
    <Section id="plan" eyebrow="07 · Plan for it" title="Demand forecast and staffing" demo="simulated history"
      lede={`Applications by course and region for the next three terms, with an 80% range, adding up across levels. On held-out terms the course-level error is ${fmt.pct1(bt.mape_model)}, versus ${fmt.pct1(bt.mape_same_term_last_year)} for "same term last year".`}>
      <div className="grid two">
        <Card title="Total applications per term">
          <Lines data={merged} x="term" xLabel="Term" yFmt={(v) => fmt.n(v)} series={[{ k: 'history', name: 'History', color: C.blue }, { k: 'forecast', name: 'Forecast (likely)', color: C.mint, width: 3 }, { k: 'low', name: '80% low', color: C.mintSoft, width: 1 }, { k: 'high', name: '80% high', color: C.mintSoft, width: 1 }]} />
        </Card>
        <Card title="Staffing it implies (likely case)" sub="Sections of 30; one TA per 25 students.">
          <Table dense cols={[{ h: 'Term', k: 'term' }, { h: 'Course', k: 'course' }, { h: 'Students', f: (r) => fmt.n(r.enrollments), num: 1 }, { h: 'Sections', k: 'sections', num: 1 }, { h: 'TAs', k: 'tas', num: 1 }]} rows={D.fc_staffing || []} />
        </Card>
      </div>
    </Section>
  )
}

function Quality({ passed, run }) {
  return (
    <Section id="quality" eyebrow="Quality" title="Built to be checked"
      lede={`${passed} of ${run} automated tests pass. Every tool is tested against known answers, edge cases and bad input. Files from CodePath are checked before use: a missing column, a personal-data column, an email hidden in any cell, out-of-order or future dates, or impossible counts stops the run with a list of problems, and nothing is written.`}>
      <Card>
        <Table dense cols={[{ h: 'Area', k: 'area' }, { h: 'Tests', k: 'tests', num: 1 }, { h: 'Passed', k: 'passed', num: 1 }, { h: 'Skipped', k: 'skipped', num: 1 }]} rows={D.tests || []} />
      </Card>
    </Section>
  )
}

function Needs() {
  const items = [
    ['Full partner list', 'We found 14 partners in public sources; CodePath reports 50+. More partners make every campus pick sharper.'],
    ['Run the choice survey', 'The 4-version questionnaire is ready to paste into Google Forms or Qualtrics.'],
    ['Funnel export + a one-cycle pilot', 'Stage dates with hashed IDs turn on the reminders; a randomized pilot turns on uplift targeting.'],
    ['Weekly outreach records', 'Activity per channel per region turns on the mix model; the regional test plan is ready.'],
    ['Course activity + outcomes', 'Anonymized weekly activity, outcomes and waitlist turn on early warning and the impact study.'],
    ['Web team + video files', 'One script tag turns on the website engine; MP4s of CodePath videos let the clip cutter run.'],
  ]
  return (
    <Section id="needs" eyebrow="Next steps" title="What we need from CodePath"
      lede="Everything runs on hashed IDs or school-level counts. A template and an input check exist for every file.">
      <div className="grid three">{items.map(([t, s]) => <Card key={t} title={t}><p className="sub">{s}</p></Card>)}</div>
    </Section>
  )
}
