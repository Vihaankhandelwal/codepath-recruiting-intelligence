// Outreach kit: a one-page brief and two ready-to-send emails for any target college, built only from public data
// (College Scorecard via the campus engine, CodePath's published facts, and the team's Week 10 career-center kit).
// Nothing here needs CodePath's internal data. [Bracketed] fields are for the sender to fill.
import D from './data'
import hubspotCsv from './files/hubspot_import.csv?raw'

const n0 = (v) => new Intl.NumberFormat('en-US').format(Math.round(+v))
const pct = (v) => `${Math.round(+v * 100)}%`

// ---- parse the HubSpot file once for web domains (quoted CSV)
function parseCsv(text) {
  const rows = []; let row = [], cell = '', q = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') q = false; else cell += c }
    else if (c === '"') q = true
    else if (c === ',') { row.push(cell); cell = '' }
    else if (c === '\n') { row.push(cell); rows.push(row); row = []; cell = '' }
    else if (c !== '\r') cell += c
  }
  if (cell || row.length) { row.push(cell); rows.push(row) }
  return rows
}
const HS = parseCsv(hubspotCsv)
const DOMAIN = Object.fromEntries(HS.slice(1).map((r) => [r[0], r[1]]))

const ALL = D.map || []
const JOBS = (D.job_meta || [{}])[0].label || 'software developer jobs'
const PARTNERS = ALL.filter((s) => s.p)
export const TARGETS = ALL.filter((s) => !s.p && s.r > 0).sort((a, b) => a.r - b.r)
const NONPARTNERS = TARGETS.length

function miles(a, b) {
  const R = 3958.8, rad = Math.PI / 180
  const dLa = (b.la - a.la) * rad, dLo = (b.lo - a.lo) * rad
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(a.la * rad) * Math.cos(b.la * rad) * Math.sin(dLo / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}
const nearestPartner = (s) => PARTNERS.map((p) => ({ p, d: miles(s, p) })).sort((a, b) => a.d - b.d)[0]
const clusterOf = (s) => (D.clusters || []).find((c) => String(c.members || '').split('; ').includes(s.n))
const mission = (s) => s.m || +s.pe >= 0.4
const kind = (s) => `${s.pu ? 'public' : 'private nonprofit'} ${s.y2 ? 'two-year college' : 'four-year university'}`
const short = (s) => s.n.replace(/-Main Campus$/, '').replace(/ District$/, '')

// The course to lead with: two-year and broad-access schools get the all-majors intro courses,
// larger CS programs get Technical Interview Prep (the course Delaware State is making a graduation requirement).
function leadCourse(s) {
  if (s.y2) return { code: 'WEB101 and CYB101', why: 'both are open to all majors with no prerequisites, and WEB101 needs no prework, so they fit students early in a CS or IT program' }
  if (+s.cs >= 1500) return { code: 'Technical Interview Prep (TIP101–103)', why: 'it targets the internship and new-grad interviews your CS students are preparing for; Delaware State is making it a graduation requirement from 2026' }
  return { code: 'Applied AI Engineering (AI110) and Technical Interview Prep', why: 'together they add AI-assisted software engineering and interview preparation alongside your existing curriculum, with free access to Claude and Claude Code in the AI course' }
}

export function kitFor(s) {
  const np = nearestPartner(s)
  const cl = clusterOf(s)
  const reach10 = Math.max(10, Math.round(+s.cs / 10 / 5) * 5)
  const lc = leadCourse(s)
  const name = short(s)
  const domain = DOMAIN[s.n] || ''
  const near = np ? `${np.p.n} (${np.d < 1 ? 'same city' : `about ${n0(np.d)} miles away`})` : ''

  const points = [
    `**${n0(s.cs)} estimated CS students.** CodePath reached at least 10% of CS students at 113 colleges in 2025; the same reach here would be about ${n0(reach10)} students a year.`,
    `**Fit score ${Math.round(s.f)} of 100** (range ${Math.round(s.fl)}–${Math.round(s.fh)} over 40 refits): ${name} looks like CodePath's current partners on size, Pell share, first-generation share, CS share, and type.`,
    mission(s) ? `**Mission match.** ${s.m ? 'Minority-serving' : 'Broad-access'}, with ${pct(s.pe)} of students on Pell grants. 74% of CodePath students are low-income, first-generation or from underrepresented groups.` : `**Pell share ${pct(s.pe)}.** Lead with career outcomes and the AI curriculum rather than the access mission.`,
    near ? `**Nearest partner: ${near}.** A peer reference ${np.d < 60 ? 'close enough for a joint info session or shared Tech Fellow' : 'in the same network to cite in the pitch'}.` : '',
    s.tj ? `**Local hiring:** the ${s.jm} metro has about ${n0(s.tj)} ${JOBS}${s.jw ? `, with a software developer median wage of $${n0(s.jw)}` : ''} (BLS OEWS), so graduates can get hired nearby.` : '',
    s.ce && s.cg > 2000 ? `**Earnings gap:** its CS graduates earn a median ${'$'}${n0(s.ce)}, about ${'$'}${n0(s.cg)} below the state norm (College Scorecard). CodePath graduates report a ${'$'}95,000 median first-year salary.` : '',
    cl ? `**Part of the ${cl.cluster} cluster** (${cl.schools} target colleges within 35 km). Pitch it alongside its neighbors as a regional cohort.` : '',
  ].filter(Boolean)

  const brief = [
    `**${s.n}**, ${s.c}, ${s.s}${domain ? ` (${domain})` : ''}`,
    `A ${kind(s)}. Ranked **#${s.r} of ${n0(NONPARTNERS)}** non-partner colleges by opportunity${s.t ? ' (top-100 target)' : ''}${s.st ? ', stable across refits' : ''}.`,
    ...points.map((p) => `- ${p}`),
    `**Lead with:** ${lc.code}, because ${lc.why}.`,
    `**The ask:** a 20-minute call about a for-credit CodePath cohort${s.y2 ? ' or a non-credit cohort for CS and IT students' : ''}, plus a listing on the career center's resources page.`,
    `**Why the model picked it:** ${s.w}.`,
  ]

  const dept = {
    to: `Chair or program lead, Computer Science${s.y2 ? ' / Computer Information Systems' : ''}, ${name}`,
    subject: `Free, for-credit computer science courses for ${name} students`,
    body: [
      `Hi [Name],`,
      ``,
      `I'm [Your name] with CodePath, a nonprofit that offers free, 10-week, instructor-led computer science courses to college students. In 2025 we ran for-credit cohorts at 65 institutions, including ${near ? np.p.n : 'Georgia State, FIU and Howard'}, and colleges can offer them for credit without adding faculty workload.`,
      ``,
      `${name} stood out to us: about ${n0(s.cs)} students in computing programs${mission(s) ? `, and ${s.m ? 'a minority-serving mission' : `${pct(s.pe)} of students on Pell grants`} that matches ours (74% of CodePath students are low-income, first-generation or from underrepresented groups)` : ''}. For ${name}, I'd suggest starting with ${lc.code}: ${lc.why}.`,
      ``,
      `Outcomes we report: a $95,000 median first-year salary for graduates, and 68% landing technical internships. Every course is $0 for students and runs online with live instruction.`,
      ``,
      `Would you be open to a 20-minute call in the next few weeks to see whether a cohort could work for your students?`,
      ``,
      `Thank you,`,
      `[Your name], CodePath`,
      `[Email] · codepath.org/higher-ed`,
    ].join('\n'),
  }

  const listing = `CodePath: free tech courses for college students. CodePath is a nonprofit that offers free, 10-week, virtual, instructor-led courses in Applied AI Engineering, Technical Interview Prep, Cybersecurity and Web Development. Courses take about 2–10 hours a week. Students must be 18+ and in the U.S.; Web Development (WEB101) and Cybersecurity (CYB101) are open to all majors. Learn more and apply at https://www.codepath.org/courses`

  const career = {
    to: `Career center, ${name}`,
    subject: 'A free tech course listing for your career site',
    body: [
      `Hi [Name],`,
      ``,
      `I'm [Your name] with CodePath, a nonprofit that offers free 10-week online tech courses for college students. Could you add CodePath to the Resources page on ${name}'s career site? The listing below is ready to paste, so there's nothing to write.`,
      ``,
      `Applications for [term] close on [deadline]. Feel free to share the dates with students.`,
      ``,
      `---`,
      listing,
      `---`,
      ``,
      `Thank you,`,
      `[Your name], CodePath`,
    ].join('\n'),
  }
  return { school: s, domain, brief, dept, career, listing }
}

// Everything for the top N targets, for mail merge (CSV) and reading (Markdown).
const csvCell = (v) => `"${String(v).replace(/"/g, '""')}"`
export function kitsCsv(n = 100) {
  const head = ['Rank', 'College', 'City', 'State', 'Domain', 'Fit', 'CS students', 'Mission list', 'Nearest partner', 'Department email subject', 'Department email body', 'Career center email subject', 'Career center email body']
  const rows = TARGETS.slice(0, n).map((s) => {
    const k = kitFor(s); const np = nearestPartner(s)
    return [s.r, s.n, s.c, s.s, k.domain, Math.round(s.f), Math.round(s.cs), mission(s) ? 'Yes' : 'No', np ? `${np.p.n} (${Math.round(np.d)} mi)` : '', k.dept.subject, k.dept.body, k.career.subject, k.career.body]
  })
  return [head, ...rows].map((r) => r.map(csvCell).join(',')).join('\n')
}
export function kitsMarkdown(n = 100) {
  const plain = (t) => t.replace(/\*\*/g, '')
  const out = ['# CodePath outreach kits: top ' + n + ' target colleges', '', 'Built from public data (College Scorecard, CodePath\'s published facts). Fill the [bracketed] fields before sending.', '']
  for (const s of TARGETS.slice(0, n)) {
    const k = kitFor(s)
    out.push(`## #${s.r} ${s.n}`, '', ...k.brief.map(plain), '', `### Email to the department`, `To: ${k.dept.to}`, `Subject: ${k.dept.subject}`, '', k.dept.body, '', `### Email to the career center`, `To: ${k.career.to}`, `Subject: ${k.career.subject}`, '', k.career.body, '', '---', '')
  }
  return out.join('\n')
}
export const findTarget = (name) => TARGETS.find((s) => s.n === name)
