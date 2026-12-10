// "Ask the project": a question-answering assistant that only answers from the project's own data.
// No API key, no server, no made-up answers: every reply is built from the datasets bundled with the site,
// and says where it came from. If it doesn't know, it says so and suggests what it can answer.
import D, { metric, find, ordinal } from './data'
import { RESEARCH } from './research'
import { kitFor } from './outreach'
import { topDrivers } from './Plan'

const nf = new Intl.NumberFormat('en-US')
const n0 = (v) => nf.format(Math.round(+v))
const pct = (v) => `${Math.round(+v * 100)}%`

const STATES = { alabama: 'AL', alaska: 'AK', arizona: 'AZ', arkansas: 'AR', california: 'CA', colorado: 'CO', connecticut: 'CT', delaware: 'DE', florida: 'FL', georgia: 'GA', hawaii: 'HI', idaho: 'ID', illinois: 'IL', indiana: 'IN', iowa: 'IA', kansas: 'KS', kentucky: 'KY', louisiana: 'LA', maine: 'ME', maryland: 'MD', massachusetts: 'MA', michigan: 'MI', minnesota: 'MN', mississippi: 'MS', missouri: 'MO', montana: 'MT', nebraska: 'NE', nevada: 'NV', 'new hampshire': 'NH', 'new jersey': 'NJ', 'new mexico': 'NM', 'new york': 'NY', 'north carolina': 'NC', 'north dakota': 'ND', ohio: 'OH', oklahoma: 'OK', oregon: 'OR', pennsylvania: 'PA', 'rhode island': 'RI', 'south carolina': 'SC', 'south dakota': 'SD', tennessee: 'TN', texas: 'TX', utah: 'UT', vermont: 'VT', virginia: 'VA', washington: 'WA', 'west virginia': 'WV', wisconsin: 'WI', wyoming: 'WY', 'district of columbia': 'DC', 'washington dc': 'DC', 'puerto rico': 'PR' }
const STATE_WORDS = new Set(Object.keys(STATES).join(' ').split(' '))
const ABBR = Object.fromEntries(Object.entries(STATES).map(([k, v]) => [v, k.replace(/\b\w/g, (c) => c.toUpperCase())]))

const ALIASES = {
  ucla: 'university of california los angeles', ucb: 'university of california berkeley', 'uc berkeley': 'university of california berkeley',
  ucsd: 'university of california san diego', uci: 'university of california irvine', ucsb: 'university of california santa barbara',
  ucr: 'university of california riverside', ucd: 'university of california davis', ucsc: 'university of california santa cruz',
  ucm: 'university of california merced', usc: 'university of southern california', nyu: 'new york university',
  sjsu: 'san jose state university', sfsu: 'san francisco state university', sdsu: 'san diego state university',
  'ut austin': 'the university of texas at austin', utsa: 'the university of texas at san antonio', utep: 'the university of texas at el paso',
  'ut dallas': 'the university of texas at dallas', utd: 'the university of texas at dallas', utrgv: 'the university of texas rio grande valley',
  asu: 'arizona state university campus immersion', fiu: 'florida international university', fau: 'florida atlantic university',
  ucf: 'university of central florida', gsu: 'georgia state university', gmu: 'george mason university', mit: 'massachusetts institute of technology',
  cuny: 'cuny', suny: 'suny', umd: 'university of maryland college park', uiuc: 'university of illinois urbana champaign',
  'georgia tech': 'georgia institute of technology main campus', nova: 'northern virginia community college', nvcc: 'northern virginia community college',
  tamu: 'texas a m university college station', 'texas a&m': 'texas a m university college station', njit: 'new jersey institute of technology',
  uh: 'university of houston', unlv: 'university of nevada las vegas', csun: 'california state university northridge',
  'cal poly pomona': 'california state polytechnic university pomona', 'cal state la': 'california state university los angeles',
}
const GENERIC = new Set(['university', 'college', 'community', 'of', 'the', 'at', 'and', 'campus', 'main', 'in', 'state', 'institute', 'school', 'district', 'technical', 'city', 'center', 'system', 'a', 'm', 'colleges', 'universities', 'schools', 'college s', 'for', 'de', 'la', 'y', 'st', 'saint', 'have', 'this', 'all', 'arts', 'sciences', 'science', 'studies'])
const STOP = new Set(['is', 'a', 'an', 'the', 'of', 'what', 'which', 'who', 'how', 'why', 'does', 'do', 'did', 'are', 'for', 'to', 'in', 'on', 'and', 'or', 'it', 'its', 'about', 'me', 'tell', 'should', 'we', 'you', 'your', 'our', 'can', 'there', 'any', 'with', 'be', 'this', 'that', 'from', 'by', 'at', 'as', 'was', 'were', 'i', 'my'])

// topic words that are only a college match when the college's whole name is in the question
const TOPIC = new Set(['metro', 'mission', 'cluster', 'clusters', 'target', 'targets', 'best', 'top', 'partner', 'partners', 'skills', 'data', 'number', 'pathway', 'jobs', 'cost', 'eastern', 'western', 'northern', 'southern', 'central', 'north', 'south', 'east', 'west', 'national', 'american', 'technology', 'applied', 'career', 'regional', 'new', 'first', 'big', 'team', 'time', 'free', 'work', 'help', 'job', 'next', 'today', 'use', 'score', 'model', 'programs', 'program', 'professional', 'online', 'global', 'hear', 'legit', 'social', 'media', 'review'])

export const norm = (s) => String(s).toLowerCase().replace(/&/g, ' and ').replace(/[–—-]/g, ' ').replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim()
const toks = (s) => norm(s).split(' ').filter(Boolean)

// ------------------------------------------------------------------ colleges
const CORE_DROP = new Set(['university', 'college', 'community', 'the', 'of', 'main', 'campus', 'district', 'at'])
const JOBS = (D.postings || [])[0] || {}
const JOB_DAY = JOBS.date || 'Nov 26, 2026'
const JOB_N = (JOBS.postings || 261).toLocaleString('en-US'), JOB_CO = JOBS.companies || 27
const SCHOOLS = (D.map || []).map((s) => ({ ...s, key: norm(s.n), tok: toks(s.n), core: toks(s.n).filter((t) => !CORE_DROP.has(t)).join(' ') }))
const DF = {}
for (const s of SCHOOLS) for (const t of new Set(s.tok)) DF[t] = (DF[t] || 0) + 1
const idf = (t) => Math.log((SCHOOLS.length + 1) / ((DF[t] || 0) + 1))

function findSchools(q) {
  let qn = ` ${norm(q)} `
  qn = qn.replace(/ uc (berkeley|davis|irvine|merced|riverside|santa barbara|santa cruz|san diego|los angeles) /g, ' university of california $1 ')
  let aliasHit = null
  for (const [a, full] of Object.entries(ALIASES)) if (qn.includes(` ${norm(a)} `)) { qn += ` ${full} `; aliasHit = full }
  if (aliasHit) { const exact = SCHOOLS.filter((s) => s.key === aliasHit || s.key.startsWith(`${aliasHit} `)); if (exact.length === 1) return exact }
  const qAll = new Set(qn.trim().split(' '))
  const qt = new Set([...qAll].filter((t) => !STOP.has(t) && t.length > 1))
  const scored = []
  for (const s of SCHOOLS) {
    const distinct = [...new Set(s.tok.filter((t) => !GENERIC.has(t) && t.length > 1))]
    if (!distinct.length) continue
    const hit = distinct.filter((t) => qt.has(t))
    if (!hit.length) continue
    if (hit.every((t) => TOPIC.has(t) || STATE_WORDS.has(t)) && !qn.includes(` ${s.key} `) && !(s.core.includes(' ') && qn.includes(` ${s.core} `))) continue
    const got = hit.reduce((a, t) => a + idf(t), 0), all = distinct.reduce((a, t) => a + idf(t), 0)
    if (Math.max(...hit.map(idf)) < 3.2) continue // matched only common words like "texas" or "southern"
    // phrase fit: every word of the name (generic ones too) that's in the question, minus half of those that aren't
    const phrase = s.tok.reduce((a, t) => a + (qAll.has(t) ? 1 : -0.5), 0)
    scored.push({ s, score: got / all + 0.02 * got, cover: got / all, got, phrase })
  }
  scored.sort((a, b) => b.score - a.score)
  if (!scored.length) return []
  const best = scored[0]
  let pool
  if (best.cover >= 0.99) pool = scored.filter((x) => x.cover >= 0.99)
  else if (best.got < 4.5 && best.cover < 0.6) return []
  else pool = scored.filter((x) => x.score >= best.score - 0.05)
  pool.sort((a, b) => b.phrase - a.phrase || b.got - a.got)
  if (pool.length > 1 && pool[0].phrase - pool[1].phrase >= 1) return [pool[0].s]
  return pool.slice(0, 6).map((x) => x.s)
}

const clusterOf = (s) => (D.clusters || []).find((c) => String(c.members || '').includes(s.n))
const kind = (s) => `${s.pu ? 'public' : 'private nonprofit'} ${s.y2 ? '2-year' : '4-year'}`

function schoolAnswer(s) {
  if (s.p) {
    const loo = (D.loo || []).find((r) => norm(r.partner) === s.key)
    const blind = (D.blind || []).find((r) => norm(r.partner_found_later) === s.key)
    return {
      text: [`**${s.n}** (${s.c}, ${s.s}) is already a CodePath partner, so it's not on the target list. It's one of the 14 partners the model learns from.`,
        loo ? `When we hid it from the model, it still ranked at the ${ordinal(loo.fit_percentile_when_hidden / 100)} percentile on fit, versus the ${ordinal(loo.cs_size_percentile / 100)} on size alone.` : '',
        blind ? `It's one of the 3 partners we found after building the first model. That model, which had never seen it, rated it ${Math.round(blind.fit_score)} out of 100.` : ''].filter(Boolean),
      sources: ['College Scorecard (Nov 2026)', 'Public CodePath partner announcements'],
    }
  }
  const cl = clusterOf(s)
  const verdict = s.t ? `It's on the **top-100 target list** (#${s.r} of ${n0(SCHOOLS.length - 14)} by opportunity).` : s.r <= 300 ? `It ranks **#${s.r}** of ${n0(SCHOOLS.length - 14)} by opportunity: a strong prospect just outside the top 100.` : `It ranks #${s.r} of ${n0(SCHOOLS.length - 14)} by opportunity, so it isn't a priority target right now.`
  return {
    text: [`**${s.n}** (${s.c}, ${s.s}), a ${kind(s)} school. ${verdict}`,
      `Fit score **${s.f}** of 100 (range ${s.fl}–${s.fh} over 40 refits${s.st ? ', stable' : ''}): how closely it resembles CodePath's current partners. About ${n0(s.cs)} CS students; ${Math.round(+s.pe * 100)}% of its students get Pell grants${s.m ? '; minority-serving' : ''}.`,
      `Why: ${s.w}.`,
      topDrivers(s) ? `In the model, its score is ${topDrivers(s)}.` : '',
      s.ce ? `CS graduates here earn a median $${n0(s.ce)}${s.cg > 2000 ? `, about $${n0(s.cg)} below the state norm, so CodePath's outcomes would be a big lift` : ''} (College Scorecard).` : '',
      s.tj ? `Local hiring: the ${s.jm} metro has about ${n0(s.tj)} ${(D.job_meta || [{}])[0].label || 'software developer jobs'} (BLS OEWS).` : '',
      cl ? `It's part of the **${cl.cluster}** cluster (${cl.schools} target schools close together), a good fit for a regional deal.` : ''].filter(Boolean),
    sources: ['College Scorecard (Nov 2026)', 'Campus engine scores'],
    followups: [`Best schools in ${ABBR[s.s] || s.s}?`, 'How does the fit score work?'],
  }
}

// ------------------------------------------------------------------ helpers for lists
const targets = (filter = () => true) => SCHOOLS.filter((s) => !s.p && s.r > 0 && filter(s)).sort((a, b) => a.r - b.r)
const line = (s) => `${s.n} (${s.c}, ${s.s}): opportunity ${n0(s.o)}, fit ${s.f}${s.m ? ', minority-serving' : ''}`

function findState(q) {
  const qn = ` ${norm(q)} `
  const names = Object.keys(STATES).sort((a, b) => b.length - a.length)
  for (const name of names) if (qn.includes(` ${name} `) && !(name === 'washington' && qn.includes('george washington'))) return STATES[name]
  const m = String(q).match(/\b([A-Z]{2})\b/g) || []
  for (const a of m) if (ABBR[a] && !['IN', 'OR', 'ME', 'OK', 'HI', 'DE', 'PA', 'MA', 'AL', 'CO', 'ID', 'LA', 'MO', 'OH'].includes(a)) return a
  for (const a of m) if (ABBR[a]) return a
  return null
}

// ------------------------------------------------------------------ written knowledge (methods, data, deliverables)
const FAQ = [
  { k: 'what is this project about overview summary purpose', a: ['This project gives CodePath a data-driven answer to "which colleges should we partner with next?", plus the material to win students there.', 'We scored every U.S. public or nonprofit college with a computer science program (2,085 schools) on how much it resembles CodePath\'s current partners and how many students it could reach. We also mapped the skills employers ask for and the doubts that stop students from applying. Everything shown on this site runs on real public data.'] },
  { k: 'who built team made consulting sjsu', a: ['Built by Vihaan Khandelwal (B.S. Data Science, San José State University) as part of the SJSU Marketing Association\'s student consulting engagement with CodePath, Fall 2026.'] },
  { k: 'data sources where data come from scorecard ipeds job feeds youtube', a: ['College data: the U.S. Department of Education\'s College Scorecard (Nov 2, 2026 release): enrollment, Pell share, first-generation share, CS completions, minority-serving status, location.', 'Partners: the 15 current CodePath partners named in public sources (14 match a school in Scorecard).', `Skills: ${JOB_N} early-career tech postings from ${JOB_CO} companies' public Greenhouse and Lever job boards (${JOB_DAY}).`, 'Doubts: our team\'s Fall 2026 SJSU student survey (1,316 respondents; results are directional) and AI-answer audit. Clips: YouTube captions of 8 CodePath videos.'] },
  { k: 'fit score how does model work positive unlabeled learning pu method algorithm', a: ['The fit score (0–100) measures how closely a college resembles CodePath\'s known partners on 7 traits: size, Pell share, first-generation share, CS share, minority-serving status, public/private, and 2-year/4-year.', 'Because a school without a partnership is "unknown", not "no", we use positive-unlabeled learning (Elkan–Noto): partners are the positives and every other school is unlabeled, so the model doesn\'t learn that non-partners are bad fits.'] },
  { k: 'opportunity score ranking how ranked rank', a: ['Opportunity = fit score × estimated CS students. A school ranks high if it looks like a CodePath partner and has many students to reach. The target list is sorted by opportunity, and each school carries a one-line reason.'] },
  { k: 'stable range refits uncertainty bootstrap', a: ['We refit the model on 40 resampled versions of the data. The fit range is the 10th–90th percentile across those refits. "Stable" means the school stays in the top 100 in at least 80% of them: 91 of the top 100 are stable.'] },
  { k: 'small schools shrinkage noisy empirical bayes community colleges', a: ['CS share is noisy at small schools, so it\'s shrunk toward the state average (empirical Bayes). That keeps a college with 40 CS students from being over- or under-rated on a few graduates. Community colleges rank high because many current CodePath partners are minority-serving and access-focused schools, and some community colleges have very large CS enrollments.'] },
  { k: 'minority serving msi hsi hbcu flag missing', a: [`${n0(metric('msi_schools'))} of the 2,085 colleges are minority-serving. Scorecard's flag is blank for some schools (including FIU and Miami Dade), so we also count enrollment-based eligibility: 25%+ Hispanic, 40%+ Black, or 20%+ Native.`] },
  { k: 'hubspot import file crm csv download', a: [`The HubSpot import file has ${n0((D.hubspot || [{}])[0].schools)} target schools as companies, each with its web domain, fit score, CS students, opportunity score, whether it's on the mission list, and the reason to call. It's ready to import into HubSpot (Contacts → Import → Companies). Download it from the "Ready to use" section.`] },
  { k: 'mission list equity pell', a: ['The mission list keeps only minority-serving schools and schools where 40% or more of students get Pell grants, ranked the same way. Use it when CodePath wants every new partnership to serve its equity mission.'] },
  { k: 'holdout plan experiment measure outreach worked', a: ['The holdout plan splits the top 100 target schools 50/50 into "reach out now" and "business as usual for one term", balanced by size and minority-serving status, with a fixed seed. Comparing the two groups after a term measures how many students targeted outreach adds. It\'s ready to run and downloadable in "Ready to use".'] },
  { k: 'reminder emails templates application finish', a: ['We wrote one email per application step (finish your application, take the assessment, confirm your spot, deadline reminders) plus a test version that answers the #1 doubt, time. They use CodePath\'s own email-tool placeholders, so no names or emails pass through our code. Download them in "Ready to use".'] },
  { k: 'survey choice conjoint questionnaire', a: ['We designed a ready-to-field student choice survey: students pick between pairs of possible CodePath courses (weekly hours, credit, certificate, format, start term, interview prep, employer access). Four versions of 12 questions, balanced so every option appears equally often. It\'s in "Ready to use"; running it would tell CodePath which course changes win the most applicants.'] },
  { k: 'privacy personal data safe student information', a: ['No personal data is used anywhere. College data is public and school-level; job postings are public; the clips come from CodePath\'s public videos. The code refuses any file with names, emails or phone numbers.'] },
  { k: 'limits limitations caveats weaknesses', a: ['Only 15 current CodePath partners are named publicly; CodePath reports for-credit cohorts at 65 institutions (2025). The full partner list would make every pick sharper. Skills are tagged with a curated dictionary (tested for false positives like "JavaScript" being counted as Java). The clip finder ranks candidates; a person should approve every clip before posting.'] },
  { k: 'next steps what need from codepath', a: ['Three things would make this stronger right away: CodePath\'s full partner list (sharper targets), CodePath\'s video files (to cut the approved clips), and a yes on running the holdout plan for one term to measure what targeted outreach adds.'] },
  { k: 'rerun update refresh new data code github', a: ['Everything is on GitHub and one command (./run_all.sh) rebuilds every result and reruns the tests. When the next College Scorecard release comes out, rerunning refreshes the target list.'] },
  { k: 'tests testing quality checked automated', a: [`${(D.tests || []).reduce((a, t) => a + +t.passed, 0)} automated tests pass. On the real data they check that all 14 partners are matched, the blind test holds, FIU and Miami Dade are flagged minority-serving, scores have no gaps, and the model beats random order and helps small partners.`] },
  { k: 'clip finder how clips found video transcripts', a: ['The clip finder reads the captions of CodePath\'s videos in one-minute windows and scores each window on keyword overlap and meaning (MiniLM sentence embeddings). It requires an answer phrase (e.g. "hours a week" for the time doubt) and centers the excerpt on the answer. A person reviews every pick.'] },
  { k: 'skills how collected tagged postings employers', a: [`We pulled ${JOB_N} internship and new-grad postings from ${JOB_CO} companies' public job boards and tagged skills with a dictionary tested against known false positives. Coverage compares each CodePath pathway's listed skills with each role family's top-10 skills. The monitors workflow refreshes them every Monday.`] },
]

// ------------------------------------------------------------------ public facts about CodePath (each with its source)
const IMPACT = 'https://www.codepath.org/news/codepath-2025-impact'
const ABOUT = 'https://www.codepath.org/about'
const FAQPAGE = 'https://www.codepath.org/courses-faq'
const P990 = 'https://projects.propublica.org/nonprofits/organizations/815338932'
const ANTH = 'https://www.anthropic.com/news/anthropic-codepath-partnership'
export const CODEPATH = [
  { k: 'what is mission about nonprofit who are they describe explain overview', a: ['CodePath is a nonprofit (founded 2017) whose mission is "reprogramming higher education to create the first AI-native generation of engineers, CTOs, and founders." It offers free, industry-vetted computer science courses and career support to college students, delivered with partner colleges.', 'It describes itself as the largest computer science education nonprofit in the U.S.'], src: [['CodePath: About', ABOUT], ['CodePath 2025 Annual Report', 'https://www.codepath.org/hubfs/2025%20Annual%20Report/CodePath%202025%20Annual%20Report.pdf']] },
  { k: 'founder founders founded started ceo leadership leaders run michael ellison nathan esquenazi tim lee history origin', a: ['CodePath was founded by Michael Ellison (Co-founder & CEO), Nathan Esquenazi and Tim Lee, Silicon Valley entrepreneurs who started CodePath.com as a technical training company and shifted to the nonprofit CodePath.org in 2017. Senior leadership also includes Brian Madigan (COO) and Chris Coleman (Chief Product Officer).'], src: [['CodePath: About', ABOUT], ['Boston University profile of Michael Ellison', 'https://www.bu.edu/cas/arts-sciences/fall-2021/michael-ellison-codepath-tech-diversity']] },
  { k: 'impact 2025 results outcomes achieve achieved accomplish accomplished achievements salary median earnings jobs internships alumni billion growth grew year', a: ['From CodePath\'s 2025 impact report:', '- Enrollment grew 47% in 2025 while cost per student fell 12%.', '- Median first-year salary for graduates: $95,000, about $20,000 above peers from traditional CS programs.', '- 62% of graduates land full-time technical jobs; 68% land technical internships.', '- Job attainment rises about 5 points with each additional CodePath course completed.', '- Cumulative first-year alumni earnings passed $1 billion.'], src: [['CodePath 2025 impact', IMPACT]] },
  { k: 'students demographics low income first generation underrepresented who serve serves served reach many', a: ['74% of CodePath students are low-income, first-generation, or from underrepresented backgrounds (2025). Over 40% come from families earning under $50,000 a year. CodePath reports 50,000+ students across more than 1,100 campuses since 2017.'], src: [['CodePath 2025 impact', IMPACT], ['Anthropic–CodePath announcement', ANTH], ['CodePath: About', ABOUT]] },
  { k: 'colleges institutions for credit partnerships tech fellows reach statewide maryland hbcu tmcf delaware howard', a: ['Institutional reach in 2025: 35 for-credit cohorts across 65 institutions, 576 Tech Fellows in 36 states, and 10%+ of CS students reached at 113 colleges. Maryland became CodePath\'s first statewide partnership; the Thurgood Marshall College Fund collaboration extended the model to 18 HBCUs; Delaware State will make Technical Interview Prep a graduation requirement starting 2026; Howard University offers CodePath\'s applied AI curriculum for credit.', 'Our campus map is built to find the next schools like these.'], src: [['CodePath 2025 impact', IMPACT], ['Anthropic–CodePath announcement', ANTH]] },
  { k: 'courses catalog pathways classes offered ai engineering interview prep web cybersecurity android ios', a: ['CodePath\'s course pathways: AI Engineering (AI110 Foundations, AI201 Applications, AI301 Open-Source Capstone), Technical Interview Prep (TIP101–103), Web Development (WEB101–103), Cybersecurity (CYB101–102), Android (AND101–102) and iOS (IOS101–102). Courses are free, virtual and about 10 weeks long.'], src: [['CodePath 2025 impact', IMPACT], ['CodePath courses', 'https://codepath.org/courses']] },
  { k: 'eligibility who can apply requirements hours per week time commitment free cost', a: ['Courses are free. Students must be 18+ and in the U.S. for the course; they\'re designed for students in computing-related majors at U.S. colleges, but WEB101 and CYB101 are open to all majors. CodePath says to set aside 2–10 hours a week per class (one 2-hour session plus homework), depending on the course.'], src: [['CodePath courses FAQ', FAQPAGE]] },
  { k: 'funding funded fund funds funders donors revenue budget finances financial 990 money grants google mackenzie scott ballmer paid pay', a: ['CodePath\'s IRS Form 990 filings (via ProPublica): 2025 revenue $31.1M and expenses $29.2M, up from $25.0M revenue in 2024 and $4.2M in 2020. Contributions were $24.8M in 2025.', 'Notable public gifts and grants include $15M (unrestricted) from MacKenzie Scott, $5M from Google.org to train 25,000 AI-native engineers, and $3M from Ballmer Group. Course pages name backers including Andreessen Horowitz, Cognizant, Comcast, Meta and Walmart.'], src: [['ProPublica Nonprofit Explorer (Form 990)', P990], ['Google.org grant', 'https://www.codepath.org/news/google.org-supports-codepath-to-train-25000-ai-native-software-engineers-in-the-next-two-years'], ['MacKenzie Scott gift', 'https://www.codepath.org/news/codepath-receives-15m-gift-mackenzie-scott']] },
  { k: 'employers employer companies corporate salesforce gitlab anthropic claude robin hood ai tutor career agent work with', a: ['Employer and tech partners from CodePath\'s 2025 report: 100% of the 2025 Salesforce Futureforce Tech Launchpad cohort converted to Salesforce internships; GitLab sponsored the first AI Open-Source Capstone; Robin Hood supported the AI Tutor and AI Career Agent.', 'In February 2026 Anthropic announced it will bring Claude and Claude Code to more than 20,000 CodePath students at community colleges, state schools and HBCUs.'], src: [['CodePath 2025 impact', IMPACT], ['Anthropic–CodePath announcement', ANTH]] },
  { k: 'goals strategy 2026 roadmap future plans 100000', a: ['CodePath\'s stated goal is to reach 100,000 students over the next several years. Its 2026 roadmap focuses on deeper integration into academic structures (for-credit courses), expanding regional ecosystems that link institutions and employers, and faster delivery of AI-native curriculum.', 'That roadmap is why this project focuses on where to partner next and on regional clusters.'], src: [['CodePath 2025 impact', IMPACT]] },
  { k: 'team size big employees staff people work there remote headquarters office', a: ['Built In lists CodePath.org with about 55 employees (10 in product and tech), working remotely; GuideStar lists its address in San Francisco, CA. (LinkedIn pages require a login, so they weren\'t used.)'], src: [['Built In: CodePath.org', 'https://builtin.com/company/codepathorg'], ['GuideStar profile', 'https://www.guidestar.org/profile/81-5338932']] },
  { k: 'milken research report computing imperative literacy', a: ['In November 2025 the Milken Institute published "The Computing Imperative: Building America\'s Talent Engine in the Age of AI", developed in partnership with CodePath, arguing that computing and AI should be treated as a new basic literacy.'], src: [['CodePath news', 'https://www.codepath.org/news/computing-is-the-new-basic-literacy']] },
]
const CP_IDX = CODEPATH.map((f) => ({ ...f, t: new Set(toks(f.k).filter((t) => !['codepath', 'code', 'path'].includes(t))) }))

const FAQ_IDX = FAQ.map((f) => ({ ...f, t: new Set(toks(f.k)) }))
function faqSearch(q, idx = [...FAQ_IDX, ...CP_IDX]) {
  const qt = toks(q).filter((t) => !STOP.has(t) && !['codepath', 'code', 'path'].includes(t))
  let best = null
  for (const f of idx) {
    const s = qt.reduce((a, t) => a + (f.t.has(t) ? 1 : [...f.t].some((k) => k.length > 4 && (k.startsWith(t) || t.startsWith(k))) ? 0.6 : 0), 0)
    if (!best || s > best.s) best = { f, s }
  }
  return best && best.s >= 1 ? best.f : null
}

// ------------------------------------------------------------------ intents
// ------------------------------------------------------------------ the team's weekly research (Google Drive deliverables)
const RS = RESEARCH.map((r) => ({ ...r, tt: new Set(toks(r.t)), ks: new Set([...toks(r.k), ...toks(r.t)].filter((x) => !STOP.has(x) && !['codepath', 'code', 'path'].includes(x))) }))
const RDF = {}
for (const r of RS) for (const x of r.ks) RDF[x] = (RDF[x] || 0) + 1
const ridf = (x) => Math.log(1 + RS.length / (RDF[x] || RS.length))
function researchSearch(q) {
  const qt = [...new Set(toks(q).filter((x) => !STOP.has(x) && !['codepath', 'code', 'path', 'students', 'student'].includes(x)))]
  if (!qt.length) return null
  let best = null, second = 0
  for (const r of RS) {
    let s = 0, hits = 0
    for (const x of qt) {
      if (r.ks.has(x)) { s += ridf(x) * (r.tt.has(x) ? 1.5 : 1); hits++ } else if (x.length > 4 && [...r.ks].some((k) => k.length > 4 && (k.startsWith(x) || x.startsWith(k)))) { s += 0.5 * ridf(x); hits++ }
    }
    if (!best || s > best.s) { second = best ? best.s : 0; best = { r, s, hits } } else if (s > second) second = s
  }
  return best && best.s > 0 ? { ...best, second } : null
}
const researchReply = (r) => ({
  key: `research:${r.id}`,
  text: r.a,
  links: (r.links || []).map(([label, href]) => ({ label, href })),
  tag: `${r.w}: ${r.t}`,
  followups: RS.filter((x) => x.w === r.w && x.id !== r.id).slice(0, 2).map((x) => `Tell me about ${x.t.toLowerCase()}`).concat(['What did the team do each week?']).slice(0, 3),
})
const RESEARCH_WORDS = ['swot', 'strength', 'weakness', 'opportunit', 'threat', 'survey', 'respond', 'seo', 'geo', 'backlink', 'ai visibility', 'chatgpt', 'gemini', 'perplexity', 'google ai', 'overview', 'competitor', 'forage', 'colorstack', 'break through', 'social', 'instagram', 'tiktok', 'youtube', 'linkedin', 'reel', 'shorts', 'content', 'post', 'website', 'site', 'button', 'apply link', 'countdown', 'portal', 'signup', 'sign up', 'waitlist', 'interest list', 'email', 'newsletter', 'creator', 'influencer', 'wikipedia', 'edu', 'career center', 'legit', 'reddit', 'review', 'trust', 'messag', 'position', 'journey', 'funnel', 'friction', 'midpoint', 'week', 'team', 'recommend', 'fact template', 'tracking', 'benchmark', 'channel', 'tech fellow', 'ambassador', 'champion', 'referral', 'enrollment', 'enrolment', 'info session', 'hypothes', 'funding mix', 'familiar', 'heard', 'aware', 'knew', 'scam', 'value', 'hear about']

const has = (q, ...words) => words.some((w) => new RegExp(`\\b${w}`, 'i').test(q))

export const START = ['Where should CodePath recruit first?', 'What did the survey find?', 'Is CodePath legit?', 'Write a pitch email to UC Riverside']
export const SUGGESTIONS = [
  'Where should CodePath recruit first?', 'What did CodePath achieve in 2025?', 'Is Florida International University a target?', 'Best schools in Texas?',
  'Why is Northern Virginia #1?', 'Which skills do employers want most?', 'What stops students from applying?',
  'How do we know the ranking works?', 'What can CodePath use today?',
  'What did the survey find?', 'How visible is CodePath in ChatGPT and Gemini?', 'Is CodePath legit?', 'Write a pitch email to UC Riverside',
]

export function answer(question) {
  const q = String(question || '').trim()
  if (!q) return { text: ['Ask me anything about the project: a college, a state, skills, student doubts, or how the model works.'], followups: SUGGESTIONS.slice(0, 4) }
  const qn = norm(q)

  if (/^(hi|hey|hello|yo|sup|help)\b/.test(qn) || has(qn, 'what can you', 'what do you know')) {
    return { text: ['Hi! I answer from the project\'s own data only. Ask me about:', '- any of the 2,085 colleges ("Is UC Riverside a target?")', '- a state ("Best schools in Georgia?")', '- the team\'s research from all 11 weeks: survey, SWOT, SEO and AI visibility, website fixes, content, email and creators', '- regional clusters, CodePath\'s partners, the skills employers want, student doubts and clips', '- an outreach email to any college ("Write a pitch email to UC Riverside")'], followups: START }
  }

  const schools = findSchools(q)
  const st = findState(q)
  const rs = researchSearch(q)
  const researchy = rs && rs.s >= 3 && has(qn, ...RESEARCH_WORDS.filter((w) => !['recommend', 'team', 'week'].includes(w)))
  if (!schools.length && has(qn, 'partner') && has(qn, 'which', 'who', 'list', 'current', 'existing', 'known', 'how many', 'partners', 'have')
    && !has(qn, 'next', 'plan', 'sign', 'new partners', 'portfolio', 'optimi')) {
    const p = SCHOOLS.filter((s) => s.p)
    return { text: [`We found **15 current CodePath partners** named in public sources; 14 match a college in Scorecard. CodePath reports for-credit cohorts at 65 institutions (2025), so its full list would sharpen every pick:`, ...p.map((s) => `- ${s.n} (${s.s})`)], sources: ['Public CodePath partner announcements'], followups: ['How do we know the ranking works?'] }
  }
  if (!researchy && has(qn, 'next step', 'do next', 'should codepath do', 'recommend', 'recommendation', 'what do you need', 'need from')) {
    return { text: ['Our recommendations:', '1. **Start with the top of the mission list.** Use the HubSpot file to work the top targets, beginning with the metro clusters, where one regional deal can bring in several colleges at once (CodePath\'s 2026 roadmap calls for exactly these regional ecosystems).', '2. **Run the outreach test for one term.** Contact half the top targets now and hold the other half, so CodePath can measure how many students targeted outreach adds.', '3. **Answer the top doubts.** Post the reviewed clips for time, getting in and cost, and record short new clips for the doubts with no good match (jobs, non-CS majors).', '4. **Field the course-choice survey** to learn which course changes win the most applicants.', 'Three things from CodePath would make it sharper: its full partner list, its video files for clip cutting, and a yes on the outreach test.'], sources: ['Project findings'], followups: ['Where should CodePath recruit first?', 'What are the regional clusters?'] }
  }
  const qLeft = toks(q).filter((t) => !STOP.has(t) && !['schools', 'colleges', 'targets', 'state'].includes(t))
  const onlyState = st && !schools.length && qLeft.length && qLeft.join(' ') === (ABBR[st] || '').toLowerCase()
  // questions about CodePath itself (mission, impact, funding, courses...) answer from its public record
  if (!schools.length && !researchy && has(qn, 'codepath', 'code path', 'they', 'their', 'organization', 'nonprofit', 'founder', 'ceo', 'funding', 'revenue', 'budget', 'donor', 'employees', 'staff', 'eligib', 'who can apply', 'annual report', 'impact report', 'salary', 'alumni', 'milken', 'anthropic', 'claude')
      && !has(qn, 'target', 'hubs?\\b', 'partner with next', 'recruit', 'rank', 'fit score', 'our ', 'model', 'skills? (do|employ)')) {
    const cp = faqSearch(q, CP_IDX) || (toks(q).filter((t) => !STOP.has(t) && !['codepath', 'code', 'path'].includes(t)).length === 0 ? CP_IDX[0] : null)
    if (cp) return { key: `codepath:${cp.k}`, weak: true, text: cp.a, links: (cp.src || []).map(([label, href]) => ({ label, href })), followups: ['What did CodePath achieve in 2025?', 'How is CodePath funded?', 'Where should CodePath recruit first?'] }
  }

  // portfolio optimizer: the best set of new partners
  if (!schools.length && has(qn, 'portfolio', 'optimi', 'best set', 'which \\d+ (schools|colleges)', 'sign next', 'next \\d+', 'plan the next', 'how many partners', 'regional hubs?', '\\d+[- ]?hubs?\\b', 'hubs? plan', 'which hubs')) {
    const k = +((qn.match(/\b(\d{1,2})\b/) || [])[1]) || 10
    const r = (D.portfolio || []).find((x) => x.k === Math.min(30, Math.max(1, k)) && x.radius_mi === 50 && x.mission_weight === 1 && x.alpha === 0.25)
    if (r) return { text: [`The optimal set of **${r.k} new partners** (50-mile hubs, reach plus mission), solved exactly as a maximal-covering integer program:`, ...r.colleges.split(' | ').map((n, i) => `${i + 1}. ${n}`), `Together: ${n0(r.cs_students_partnered)} CS students at the new partners and ${n0(r.cs_students_nearby)} more at ${r.nearby_colleges} nearby colleges a hub can reach. That's ${(r.gain_vs_top_k * 100).toFixed(1)}% more reach than taking the top ${r.k} one by one. Change the number and settings in the Plan section.`], sources: ['Portfolio optimizer (HiGHS)', 'College Scorecard (Nov 2026)'], followups: ['Plan the next 20 partners', 'How do we know the ranking works?'] }
  }
  // grow: funders, hub sponsors, earnings gap
  if (!schools.length && has(qn, 'funder', 'foundation', 'grant', 'donor', 'fundrais', 'who (should|to) (pitch|ask)', 'philanthrop')) {
    const fp = D.funder_prospects || [], fm = (D.funder_meta || [])[0]
    if (!fp.length) return { text: ['The funder scan reads foundations\' IRS grant filings on GitHub Actions and is still running. When it finishes, the Grow section lists foundations that fund CodePath\'s peers but not CodePath.'], sources: ['IRS Form 990 e-file data'] }
    return { text: [`Foundations to pitch, ranked by link prediction on ${n0(fm.grants)} grants from IRS filings (they fund CodePath's peers but not CodePath):`, ...fp.slice(0, 8).map((r, i) => `${i + 1}. **${r.funder}** (${r.state}): funds ${r.peers_funded}`), 'The full list is in the Grow section.'], sources: ['IRS Form 990-PF and Schedule I e-file data'], followups: ['Which employers could sponsor the hubs?', 'Where would CodePath have the most impact?'] }
  }
  if (!schools.length && has(qn, 'sponsor', 'employers? (near|for|could)', 'which employers', 'companies (near|hiring)')) {
    const hubs = D.hub_summary || [], emp = D.hub_employers || []
    return { text: ['Employer sponsors near the 10 recommended hubs (open intern and new-grad tech roles within 50 miles, plus metro software jobs from BLS):', ...hubs.map((h) => { const e = emp.filter((x) => x.hub === h.name).map((x) => x.company); return `- **${h.name}** (${h.city}, ${h.state}): ${e.length ? e.join(', ') : 'no tracked employer nearby yet'}${h.tech_jobs ? `; ${n0(h.tech_jobs)} software jobs in the metro` : ''}` })], sources: ['Public job boards', 'BLS OEWS'], followups: ['Which 10 schools should we sign next?'] }
  }
  if (!schools.length && has(qn, 'earn', 'salary gap', 'most impact', 'biggest impact', 'where would codepath', 'lift')) {
    const g = (D.map || []).filter((s) => !s.p && s.ce > 0 && s.o > 0).sort((a, b) => b.o * (0.8 + 0.4 * b.gi) - a.o * (0.8 + 0.4 * a.gi)).slice(0, 8)
    if (g.length) return { text: ['Targets where CS graduates earn least relative to their state, weighted by opportunity (College Scorecard earnings by program):', ...g.map((s, i) => `${i + 1}. **${s.n}**, ${s.s}: CS grads earn $${n0(s.ce)} vs a $${n0(s.sm)} state norm`), 'CodePath reports a $95,000 median first-year salary, so the lift is largest here.'], sources: ['College Scorecard field-of-study data'] }
  }
  // live monitors
  if (has(qn, 'website (health|check)', 'site check', 'monitor', 'is (the|codepath.?s) (web)?site broken', 'dead (button|link)', 'broken link')) {
    const sc = D.site_check || []
    if (!sc.length) return { text: ['The website checker runs every Monday on GitHub Actions and hasn\'t posted its first result yet. It tests codepath.org\'s apply path for dead Apply buttons, broken links, out-of-date terms, mismatched numbers and internal wording.'], sources: ['Weekly monitors'] }
    const real = sc.filter((r) => r.check !== 'none')
    return { text: [`Website check from ${sc[0].checked}: ${real.length ? `${real.length} issue${real.length > 1 ? 's' : ''} found.` : 'no issues found.'}`, ...real.slice(0, 8).map((r) => `- **${r.page}**: ${r.detail}`)], sources: ['Weekly website checker (GitHub Actions)'], followups: ["What's wrong with the website?"] }
  }

  // the team's weekly research: answer when the question is clearly about it
  if (rs && !schools.length && !st && has(qn, ...RESEARCH_WORDS) && rs.s >= 2.2 && rs.hits >= 1 && !has(qn, 'skills? (do|employ)', 'employers? want', 'which skills', 'stop students', 'what stops', 'doubts?', 'clip', 'outreach test', 'test plan', 'holdout', 'hubspot', 'mission list', 'target list', 'download')) {
    return researchReply(rs.r)
  }

  // school and state questions
  const wantsList = has(qn, 'best', 'top', 'targets?', 'schools', 'colleges', 'where', 'recruit', 'list', 'which', 'prospects?')

  if (st && (wantsList || onlyState) && !(schools.length === 1 && has(qn, 'is ', 'why'))) {
    const list = targets((s) => s.s === st)
    const parts = SCHOOLS.filter((s) => s.p && s.s === st)
    const cls = (D.clusters || []).filter((c) => String(c.states).includes(st))
    if (!list.length) return { text: [`No colleges in ${ABBR[st] || st} made it into the scored set.`] }
    return {
      text: [`**${ABBR[st] || st}**: ${list.length} colleges scored, ${list.filter((s) => s.t).length} in the national top 100. The best opportunities:`,
        ...list.slice(0, 6).map((s) => `- #${s.r} ${line(s)}`),
        parts.length ? `Existing CodePath partners there: ${parts.map((s) => s.n).join(', ')}.` : `CodePath has no known partner in ${ABBR[st] || st} yet.`,
        cls.length ? `Regional cluster${cls.length > 1 ? 's' : ''}: ${cls.map((c) => `${c.cluster} (${c.schools} schools)`).join('; ')}.` : ''].filter(Boolean),
      sources: ['College Scorecard (Nov 2026)', 'Campus engine scores'],
      followups: [`Why is ${list[0].n} ranked so high?`, 'What are the regional clusters?'],
    }
  }

  if (schools.length === 1 && !schools[0].p && has(qn, 'email', 'pitch', 'outreach', 'reach out', 'contact', 'write to', 'draft', 'brief', 'kit')) {
    const k = kitFor(schools[0]); const career = has(qn, 'career')
    const m = career ? k.career : k.dept
    return { text: [`Here's a ready-to-send email to the ${career ? 'career center' : 'CS department'} at **${schools[0].n}**. Fill the [bracketed] fields. The Outreach kit section has the full brief and both emails.`], pre: `Subject: ${m.subject}\n\n${m.body}`, sources: ['College Scorecard (Nov 2026)', 'CodePath 2025 impact report'], followups: [career ? `Write a pitch email to ${schools[0].n}` : `Write a career center email to ${schools[0].n}`, `Tell me about ${schools[0].n}`] }
  }
  if (schools.length === 1) return schoolAnswer(schools[0])
  if (schools.length > 1 && !has(qn, 'top', 'best', 'list')) {
    return {
      text: ['I found more than one college that matches. Which one do you mean?', ...schools.map((s) => `- ${s.n} (${s.c}, ${s.s})${s.p ? ', CodePath partner' : `: #${s.r}`}`)],
      followups: schools.slice(0, 3).map((s) => `Tell me about ${s.n}`),
    }
  }

  if (has(qn, 'partner') && has(qn, 'which', 'who', 'list', 'current', 'existing', 'known', 'how many', 'partners')) {
    const p = SCHOOLS.filter((s) => s.p)
    return { text: [`We found **15 current CodePath partners** named in public sources; 14 match a college in Scorecard. CodePath reports for-credit cohorts at 65 institutions (2025), so its full list would sharpen every pick:`, ...p.map((s) => `- ${s.n} (${s.s})`)], sources: ['Public CodePath partner announcements'], followups: ['How do we know the ranking works?'] }
  }

  if (has(qn, 'cluster', 'region', 'metro', 'nearby', 'statewide', 'state deal')) {
    return { text: ['Groups of 3+ top-300 target schools within 35 km of each other, good candidates for a regional or statewide deal:', ...(D.clusters || []).map((c) => `- **${c.cluster}**: ${c.schools} schools (${c.msi_schools} minority-serving), ~${n0(c.cs_students)} CS students`)], sources: ['Campus engine (DBSCAN clustering on school locations)'], followups: ['Best schools in New Jersey?'] }
  }

  if (has(qn, 'fit score', 'how does (the )?(model|ranking|score)', 'method', 'algorithm', 'positive unlabeled')) {
    const f = FAQ_IDX.find((x) => x.k.startsWith('fit score'))
    return { text: [...f.a, 'Opportunity = fit score × estimated CS students, so a school ranks high when it looks like a partner and has many students to reach.'], sources: ['Project documentation'], followups: ['How do we know the ranking works?', 'Why is Northern Virginia #1?'] }
  }
  if (has(qn, 'trust', 'accura', 'valid', 'blind', 'how do (we|you) know', 'works?', 'proof', 'evidence', 'reliab', 'check')) {
    const rec = D.recovery || []
    return {
      text: ['Three checks:', `- **Hidden-partner test.** We hide known partners from training and see where they land. Over 20 random splits their median rank is the ${ordinal(find(rec, 'method', 'Fit model').median_percentile)} percentile (random order: 50th; biggest CS program first: ${ordinal(find(rec, 'method', 'Biggest CS program first').median_percentile)}).`,
        `- **Blind test.** The first model was built on 11 partners. It already rated the 3 we found later at ${(D.blind || []).map((b) => Math.round(b.fit_score)).join(', ')} out of 100, without ever seeing them.`,
        `- **Stability.** Refit on 40 resampled datasets, ${n0(metric('stable_in_top100'))} of the top 100 stay in the top 100.`,
        `The fit score earns its place at smaller schools: hidden one at a time, smaller partners rank ${Math.round(metric('loo_small_partners_fit_minus_size_pts'))} points higher on fit than on size alone.`],
      sources: ['Campus engine model checks'], followups: ['How does the fit score work?'],
    }
  }

  const DOUBT_SYN = { time: ['time', 'hours', 'busy', 'workload', 'commitment'], get_in: ['get in', 'accepted', 'admission', 'selective', 'acceptance'], free: ['free', 'cost', 'price', 'pay', 'money', 'tuition', 'bootcamp'], what: ['what is codepath', 'heard of', 'awareness', 'know what'], jobs: ['internship or job', 'help me get', 'career outcome'], non_cs: ['non cs', 'major', 'not a cs'], ai_course: ['ai course', 'ai class'], cyber_course: ['cyber', 'security course'] }
  const doubtMode = has(qn, 'doubt', 'clip', 'video', 'barrier', 'stop', 'hesitat', 'worr', 'apply', 'will i', 'do i', 'is it really', 'legit')
  if (doubtMode && !has(qn, 'doubts', 'what stops', 'barriers', 'stop students')) {
    const one = (D.doubts || []).find((d) => (DOUBT_SYN[d.id] || []).some((w) => ` ${qn} `.includes(` ${w}`)))
    if (one) {
      const tag = { good: 'good match', partial: 'usable with a caption', miss: 'no good clip yet; record a short new one' }
      return { text: [`**"${one.doubt}"**: ${one.evidence}.`, `Best answer in CodePath's videos: ${one.video} at ${one.start} (${tag[one.review] || 'not reviewed'}). ${one.review_note || ''}`, `Where to answer it: ${one.answered_by}.`], links: /^https:\/\//.test(one.link) ? [{ href: one.link, label: `Watch at ${one.start}` }] : [], sources: ['SJSU student survey, Fall 2026 (1,316 respondents, directional)', 'CodePath YouTube captions'], followups: ['What stops students from applying?'] }
    }
  }

  if (has(qn, 'skill', 'employer', 'hiring', 'job', 'internship', 'python', 'java', 'sql', 'cloud', 'llm', 'ai skill', 'machine learning', 'pathway', 'coverage', 'curriculum')) {
    const sk = [...(D.skills || [])].sort((a, b) => b.share - a.share)
    const named = sk.filter((s) => toks(s.skills).some((t) => t.length > 1 && !GENERIC.has(t) && ` ${qn} `.includes(` ${t} `)))
    const ROLE = has(qn, 'ai', 'ml', 'machine learning', 'data science') ? 'AI / ML / Data science' : has(qn, 'data', 'analytics') ? 'Data / Analytics' : has(qn, 'web', 'full stack', 'frontend') ? 'Web / Full-stack' : has(qn, 'security', 'cyber') ? 'Security' : has(qn, 'mobile', 'ios', 'android') ? 'Mobile' : has(qn, 'software') ? 'Software engineering (general)' : null
    if (ROLE && has(qn, 'pathway', 'coverage', 'cover', 'curriculum', 'course')) {
      const rows = (D.coverage || []).filter((c) => c.role === ROLE && +c.coverage > 0).sort((a, b) => b.coverage - a.coverage)
      if (rows.length) return { text: [`For **${ROLE}** jobs, the share of the role's top-10 skill demand each CodePath pathway teaches:`, ...rows.map((c) => `- **${c.pathway}**: ${pct(c.coverage)}${c.covered_skills ? ` (${c.covered_skills})` : ''}`), 'A student who takes the top two together covers more, since the pathways teach different skills.'], sources: [`Public job feeds (${JOB_DAY})`, 'CodePath courses page'], followups: ['Which skills do employers want most?'] }
    }
    if (has(qn, 'pathway', 'coverage', 'cover', 'curriculum', 'course')) {
      const best = {}
      for (const c of D.coverage || []) if (!best[c.pathway] || +c.coverage > +best[c.pathway].coverage) best[c.pathway] = c
      return { text: ['How much of each role\'s top-10 skill demand each CodePath pathway teaches (best-matching role):', ...Object.values(best).sort((a, b) => b.coverage - a.coverage).map((c) => `- **${c.pathway}**: ${pct(c.coverage)} of ${c.role}${c.covered_skills ? ` (${c.covered_skills})` : ''}`)], sources: [`Public job feeds (${JOB_DAY})`, 'CodePath courses page'] }
    }
    return {
      text: [named.length ? named.map((s) => `**${s.skills}** appears in ${pct(s.share)} of early-career tech postings.`).join(' ') : `Across ${JOB_N} internship and new-grad postings from ${JOB_CO} companies, the most-requested skills are:`,
        ...(named.length ? [] : sk.slice(0, 8).map((s) => `- ${s.skills}: ${pct(s.share)}`)),
        'Soft skills such as communication appear in almost every posting and are left out.'],
      sources: [`Public Greenhouse and Lever job feeds (${JOB_DAY})`], followups: ['How well do CodePath pathways cover these skills?'],
    }
  }

  if (has(qn, 'doubt', 'clip', 'video', 'barrier', 'stop', 'hesitat', 'worr', 'apply', 'free', 'time', 'get in', 'non cs', 'legit')) {
    const ds = D.doubts || []
    const one = ds.find((d) => toks(d.doubt).filter((t) => !STOP.has(t) && t.length > 2).some((t) => ` ${qn} `.includes(` ${t} `)) && !has(qn, 'doubts', 'what stops', 'barriers'))
    const tag = { good: 'good match', partial: 'usable with a caption', miss: 'no good clip yet; record a short new one' }
    if (one) return { text: [`**"${one.doubt}"**: ${one.evidence}.`, `Best answer in CodePath's videos: ${one.video} at ${one.start} (${tag[one.review] || 'not reviewed'}). ${one.review_note || ''}`, `Where to answer it: ${one.answered_by}.`], links: /^https:\/\//.test(one.link) ? [{ href: one.link, label: `Watch at ${one.start}` }] : [], sources: ['SJSU student survey, Fall 2026 (1,316 respondents, directional)', 'CodePath YouTube captions'] }
    return { text: ['The doubts that stop students from applying, from our survey and AI-answer audit, with the best clip we found in CodePath\'s own videos:', ...ds.map((d) => `- **${d.doubt}** ${d.evidence}. Clip: ${tag[d.review] || 'not reviewed'}.`)], sources: ['SJSU student survey, Fall 2026 (1,316 respondents, directional)', 'CodePath YouTube captions'], followups: ['Do I have time for this?', 'Is it really free?'] }
  }

  if (has(qn, 'today', 'use now', 'ready', 'deliverable', 'download', 'hand', 'give', 'get from')) {
    return { text: ['Ready to use today (download them in "Ready to use"):', `- **HubSpot import file**: ${n0((D.hubspot || [{}])[0].schools)} target schools with domains, scores and a reason to call`, '- **Holdout plan**: the top 100 targets split into "reach out now" and "hold for one term", to measure what outreach adds', '- **Reminder emails**: one per application step, plus a test version', '- **Student choice survey**: ready to paste into Google Forms', '- **Outreach kits**: a brief plus department and career-center emails for each of the top 100 targets', '- **The target map and lists** on this site, refreshable with one command'], followups: ['What do we need from CodePath?'] }
  }

  if (has(qn, 'how many', 'number of', 'count')) {
    return { text: [`${n0(metric('schools'))} colleges scored, ${n0(metric('msi_schools'))} minority-serving, 14 known partners matched, 100 top targets (91 stable), ${n0((D.hubspot || [{}])[0].schools)} schools in the HubSpot file, ${(D.clusters || []).length} regional clusters.`], sources: ['Campus engine'] }
  }

  if (has(qn, 'top', 'best', 'first', 'where should', 'recruit', 'target', 'priority', 'mission', 'msi', 'hispanic', 'hbcu')) {
    const mission = has(qn, 'mission', 'msi', 'minority', 'hispanic', 'hbcu', 'pell', 'equity')
    const y2 = has(qn, 'community', '2 year', 'two year') ? 1 : has(qn, '4 year', 'four year', 'universit') ? 0 : null
    const hb = has(qn, 'hbcu', 'black')
    const list = targets((s) => (!mission || s.m || +s.pe >= 0.4) && (y2 == null || s.y2 === y2) && (!hb || /HBCU|Black/.test(s.w)))
    return {
      text: [`Top ${mission ? 'mission-list ' : ''}${y2 === 1 ? 'community college ' : y2 === 0 ? '4-year ' : ''}${hb ? 'HBCU ' : ''}targets by opportunity (fit × CS students):`, ...list.slice(0, 8).map((s, i) => `${i + 1}. ${line(s)}`)],
      sources: ['College Scorecard (Nov 2026)', 'Campus engine scores'],
      followups: [`Why is ${list[0]?.n} ranked so high?`, 'Top mission-list targets?', 'What are the regional clusters?'],
    }
  }

  const f = faqSearch(q)
  if (f) return { key: `faq:${f.k}`, text: f.a, links: (f.src || []).map(([label, href]) => ({ label, href })), sources: f.src ? undefined : ['Project documentation'], followups: SUGGESTIONS.slice(0, 3), weak: true }
  if (rs && rs.s >= 1.6) return { ...researchReply(rs.r), weak: true }

  return { text: ['I don\'t have an answer for that in the project data. I can answer questions about a specific college or state, the target list, the team\'s weekly research (survey, SWOT, SEO and AI visibility, website, content, creators), employer skills, student doubts, and how the model was built, or draft an outreach email to a college.'], followups: START, fallback: true }
}

// Every written answer, for search by meaning (ai.js). Each item carries the reply to show when it is the best match.
const plain = (t) => String(t).replace(/\*\*/g, '')
export function knowledgeItems() {
  const items = []
  for (const r of RS) items.push({ key: `research:${r.id}`, text: `${r.t}. ${r.k}. ${r.a.map(plain).join(' ')}`.slice(0, 1200), reply: researchReply(r) })
  for (const f of FAQ_IDX) items.push({ key: `faq:${f.k}`, text: `${f.k}. ${f.a.map(plain).join(' ')}`.slice(0, 1200), reply: { text: f.a, sources: ['Project documentation'] } })
  for (const f of CP_IDX) items.push({ key: `codepath:${f.k}`, text: `${f.k}. ${f.a.map(plain).join(' ')}`.slice(0, 1200), reply: { text: f.a, links: (f.src || []).map(([label, href]) => ({ label, href })) } })
  for (const d of D.doubts || []) items.push({ key: `doubt:${d.id}`, text: `Student doubt: ${d.doubt} ${d.query || ''}. Survey evidence: ${d.evidence}.`, reply: { text: [`**"${d.doubt}"**: ${d.evidence}.`, `Best answer in CodePath's videos: ${d.video} at ${d.start}. ${d.review_note || ''}`, `Where to answer it: ${d.answered_by}.`], links: /^https:\/\//.test(d.link) ? [{ href: d.link, label: `Watch at ${d.start}` }] : [] } })
  return items
}
