"""Builds CodePath website code files: HubSpot-ready snippets, head schema, and previews.
Run from anywhere: python3 website_code/tools/build.py  (writes into website_code/; set OUT=dir to write elsewhere)"""
import json, os, html

OUT = os.environ.get("OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # website_code/
APPLY = "https://applications.codepath.org/"
FAQ_URL = "https://www.codepath.org/courses-faq"
CHECKED = "November 27, 2026"

CSS = """<style>
/* CodePath GEO blocks. Every rule is scoped to .cp-geo so nothing else on the page changes.
   Fonts are inherited from the HubSpot theme. */
.cp-geo{--cp-navy:#1d2b55;--cp-purple:#5b5ff0;--cp-green:#2bb673;--cp-line:#c9cde0;
  color:var(--cp-navy);font-family:inherit;max-width:1000px;margin:0 auto;padding:40px 20px;box-sizing:border-box}
.cp-geo *{box-sizing:border-box}
.cp-geo .cp-label{font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--cp-green);text-align:center;margin:0 0 6px}
.cp-geo h2{font-size:clamp(28px,4vw,40px);font-weight:400;text-align:center;margin:0 0 10px;line-height:1.2}
.cp-geo h1{font-size:clamp(32px,5vw,52px);font-weight:400;line-height:1.15;margin:8px 0 18px}
.cp-geo h3{font-size:22px;font-weight:500;margin:30px 0 8px}
.cp-geo .cp-glance{text-align:center;font-size:16px;font-weight:500;margin:0 0 22px}
.cp-geo .cp-glance strong{color:var(--cp-purple)}
.cp-geo .cp-answer{border:2px solid var(--cp-purple);border-radius:14px;padding:24px 30px;background:#f4f4ff;font-size:19px;line-height:1.6;margin:0 0 8px}
.cp-geo .cp-answer p{margin:0}
.cp-geo .cp-answer .cp-answer-label{font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--cp-purple);margin:0 0 8px}
.cp-geo .cp-faq{margin:10px 0 0}
.cp-geo .cp-faq details{border-bottom:1px solid var(--cp-line)}
.cp-geo .cp-faq summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;padding:16px 4px;font-size:19px}
.cp-geo .cp-faq summary::-webkit-details-marker{display:none}
.cp-geo .cp-faq summary::after{content:"+";color:var(--cp-purple);font-size:24px;line-height:1;margin-left:16px}
.cp-geo .cp-faq details[open] summary::after{content:"\\2013"}
.cp-geo .cp-faq details p{margin:0;padding:0 4px 16px;font-size:16px;line-height:1.55;color:#3b466b}
.cp-geo .cp-crumb{font-size:14px;font-weight:500;color:var(--cp-purple)}
.cp-geo .cp-crumb a{color:inherit;text-decoration:none}
.cp-geo .cp-grid{display:grid;grid-template-columns:1fr 300px;gap:40px;align-items:start}
.cp-geo .cp-facts{border:1px solid #d9dcec;border-radius:14px;padding:20px;background:#fbfbff}
.cp-geo .cp-facts h4{font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;margin:0 0 10px}
.cp-geo .cp-facts table{width:100%;border-collapse:collapse;font-size:15px}
.cp-geo .cp-facts td{padding:6px 0;border-bottom:1px solid #eceef5;vertical-align:top}
.cp-geo .cp-facts td:last-child{text-align:right;font-weight:500}
.cp-geo .cp-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:26px}
.cp-geo .cp-card{border:1px solid #d9dcec;border-radius:14px;padding:22px;background:#fbfbff}
.cp-geo .cp-card h4{font-size:20px;font-weight:600;margin:0 0 10px}
.cp-geo .cp-card ul{margin:0;padding-left:18px}
.cp-geo .cp-card li{font-size:15.5px;line-height:1.55;color:#33406a;margin-bottom:6px}
.cp-geo .cp-card .cp-proof{font-size:13px;font-weight:500;color:var(--cp-purple);margin:8px 0 0}
.cp-geo .cp-levels{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.cp-geo .cp-level{border-radius:10px;padding:14px;background:#e9f8f0}
.cp-geo .cp-level b{display:block;font-size:18px}
.cp-geo .cp-btn{display:inline-block;background:var(--cp-purple);color:#fff;font-size:17px;font-weight:500;padding:14px 26px;border-radius:6px;margin-top:22px;text-decoration:none}
.cp-geo .cp-btn:hover{opacity:.92}
.cp-geo .cp-src{font-size:13px;line-height:1.6;color:#6a7393;margin-top:18px}
.cp-geo .cp-src a{color:inherit}
.cp-geo ol{padding-left:20px;line-height:1.7}
@media (max-width:820px){.cp-geo .cp-grid,.cp-geo .cp-cards,.cp-geo .cp-levels{grid-template-columns:1fr}}
</style>"""

def esc(s): return html.escape(s, quote=False)

def faq_html(faqs, open_first=True):
    out = ['<div class="cp-faq">']
    for i, (q, a) in enumerate(faqs):
        op = " open" if (i == 0 and open_first) else ""
        out.append(f'  <details{op}>\n    <summary>{esc(q)}</summary>\n    <p>{esc(a)}</p>\n  </details>')
    out.append('</div>')
    return "\n".join(out)

def faq_schema(faqs):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}

def course_schema(name, code, desc, url, hours):
    return {"@type": "Course", "name": name, "courseCode": code, "description": desc, "url": url,
            "provider": {"@type": "Organization", "name": "CodePath", "sameAs": "https://www.codepath.org"},
            "offers": [{"@type": "Offer", "category": "Free", "price": 0, "priceCurrency": "USD"}],
            "hasCourseInstance": [{"@type": "CourseInstance", "courseMode": "Online", "courseWorkload": hours}]}

def breadcrumb(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}

def head(graph):
    data = {"@context": "https://schema.org", "@graph": graph}
    return ('<!-- Paste into HubSpot: page editor > Settings > Advanced > "Head HTML". -->\n'
            '<script type="application/ld+json">\n' + json.dumps(data, indent=2, ensure_ascii=False) + '\n</script>\n')

def write(path, text):
    p = os.path.join(OUT, path); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)

def preview(title, body, head_html, note):
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} (preview)</title>
<style>body{{margin:0;font-family:Poppins,Arial,sans-serif;background:#fff}}
.pv-note{{background:#fff4e5;border-bottom:1px solid #f0c27b;padding:10px 20px;font:14px Arial,sans-serif;color:#7a4b00}}</style>
{head_html}</head><body>
<div class="pv-note">Preview only: {esc(note)}</div>
{body}
</body></html>
"""

# ---------- 1 & 2: existing course pages ----------
GEN_FAQ_FREE = ("Is it really free?", "Yes. CodePath is a nonprofit, and the course is provided at no cost to students. Industry partners help cover the cost of the program.")
GEN_FAQ_CERT = ("Do I get a certificate?", "Yes. Students who successfully complete the course receive a certificate from CodePath.")
GEN_FAQ_DEADLINE = ("When is the deadline?", "Applications for Spring 2027 are open now at applications.codepath.org. [CodePath: add the Spring 2027 deadline here, and update it each term from the fact template.]")
GEN_FAQ_APPLY = ("What's the application like?", "Start the application and pick a cohort, complete the application, then submit the placement assessment. Only applications with the assessment submitted are reviewed. If you're admitted, you confirm your spot. Add admissions@codepath.org to your contacts so you don't miss emails.")

PAGES = {
 "01_cybersecurity_course_page": dict(
   title="Cybersecurity Pathway", code="CYB101", course="Intro to Cybersecurity (CYB101)",
   url="https://www.codepath.org/courses/cybersecurity",
   hero_before="Hands-on labs and Blue Team techniques, taught by senior engineers, at no-cost to CS students.",
   hero_after="Hands-on labs and Blue Team techniques, taught by senior engineers. Free for all majors, no prerequisites.",
   glance_before="Course at a glance: 10 weeks · 4–9 hrs/wk · Virtual, instructor-led · No-cost",
   glance_after="Course at a glance: 10 weeks · 4–9 hrs/wk · Virtual, instructor-led · Free · Open to all majors",
   answer="Intro to Cybersecurity (CYB101) is a free, 10-week, virtual course open to all majors, with no prerequisites. Plan on 4–9 hours a week. To apply, complete the application and the placement assessment. Students who finish earn a CodePath certificate.",
   faqs=[GEN_FAQ_FREE,
         ("Who can apply?", "Students who are 18 or older by the start of the course and in the U.S. for the full course. Intro to Cybersecurity is open to all majors, with no prerequisites."),
         ("How much time does it take?", "Plan on 4–9 hours a week for 10 weeks. The course is virtual and instructor-led."),
         GEN_FAQ_APPLY, GEN_FAQ_DEADLINE, GEN_FAQ_CERT],
   hours="4–9 hours per week for 10 weeks"),
 "02_applied_ai_course_page": dict(
   title="Applied AI Engineering Pathway", code="AI110", course="Applied AI Engineering (AI110)",
   url="https://www.codepath.org/courses/applied-ai-engineering",
   hero_before="Ten weeks of hands-on AI engineering, taught by senior engineers, at no-cost to CS students.",
   hero_after="Ten weeks of hands-on AI engineering, taught by senior engineers. Free for U.S. CS and software students.",
   glance_before="Course at a glance: Free access to Claude and Claude Code · 10 weeks · 4–9 hrs/wk · Virtual, instructor-led · No-cost",
   glance_after="Course at a glance: Free access to Claude and Claude Code · 10 weeks · 4–9 hrs/wk · Virtual, instructor-led · $0 to students · Placement assessment",
   answer="Applied AI Engineering is a free, 10-week, virtual course for U.S. college students in computer science or software-related programs who know Python or Java. Plan on 4–9 hours a week. To apply, complete the application and the placement assessment. Students who finish earn a CodePath certificate.",
   faqs=[GEN_FAQ_FREE,
         ("Who can apply?", "Students who are 18 or older by the start of the course, in the U.S. for the full course, and enrolled in (or graduated from) a computer science or software-related degree program. You should be comfortable programming in Python or Java."),
         ("How much time does it take?", "Plan on 4–9 hours a week for 10 weeks. The course is virtual and instructor-led."),
         GEN_FAQ_APPLY, GEN_FAQ_DEADLINE, GEN_FAQ_CERT],
   hours="4–9 hours per week for 10 weeks"),
}

for folder, p in PAGES.items():
    glance_html = p["glance_after"].replace("Course at a glance:", "<strong>Course at a glance:</strong>", 1)
    block = f"""<!-- CodePath GEO update: {p['title']} page ({p['url']})
     Paste into a HubSpot "Rich text" or "Custom HTML" module placed directly under the hero.
     It replaces the current "{p['title']}" heading and "Course at a glance" line. Keep the existing course description paragraph below it. -->
{CSS}
<section class="cp-geo" aria-labelledby="cp-{p['code'].lower()}-title">
  <h2 id="cp-{p['code'].lower()}-title">{esc(p['title'])}</h2>
  <p class="cp-glance">{glance_html}</p>
  <div class="cp-answer">
    <p class="cp-answer-label">The short answer</p>
    <p>{esc(p['answer'])}</p>
  </div>
</section>
<section class="cp-geo" aria-labelledby="cp-{p['code'].lower()}-faq" style="padding-top:0">
  <h2 id="cp-{p['code'].lower()}-faq" style="font-size:32px">Common questions</h2>
{faq_html(p['faqs'])}
  <p style="text-align:center"><a class="cp-btn" href="{APPLY}">Apply for Spring 2027</a></p>
</section>
"""
    graph = [course_schema(p["course"], p["code"], p["answer"], p["url"], p["hours"]), faq_schema(p["faqs"])]
    hd = head(graph)
    changes = f"""# {p['title']} page: text changes ({p['url']})

These are plain text edits in the HubSpot page editor. No code needed.

## 1. Hero line (under the main headline)
BEFORE: {p['hero_before']}
AFTER:  {p['hero_after']}

## 2. "Course at a glance" line
BEFORE: {p['glance_before']}
AFTER:  {p['glance_after']}

## 3. Answer block and FAQ
Paste `answer_block_and_faq.html` into a Rich text (source view) or Custom HTML module under the hero.

## 4. Schema
Paste `head_schema.html` into Settings > Advanced > Head HTML for this page.
After publishing, run the page through https://search.google.com/test/rich-results and https://validator.schema.org.
Note: since Aug 2023 Google shows FAQ rich results only for government and health sites, so the value here is
machine-readable facts for AI tools and search, not a special snippet.

Facts checked against codepath.org/courses-faq and this course page on {CHECKED}.
"""
    write(f"{folder}/answer_block_and_faq.html", block)
    write(f"{folder}/head_schema.html", hd)
    write(f"{folder}/text_changes.md", changes)
    write(f"previews/{folder}.html", preview(p["title"], block, hd, "this shows the new block on its own. On the live site it sits under the existing hero."))

# ---------- 3-5: new pages ----------
def facts_table(rows):
    return "<table>" + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>"

NEW = {}

cy_faqs = [("Do I need to know how to code?", "No. Intro to Cybersecurity (CYB101) has no prerequisites and is open to all majors. You learn the fundamentals in hands-on labs."),
           GEN_FAQ_FREE, GEN_FAQ_CERT]
NEW["03_new_page_free_cybersecurity_course"] = dict(
  slug="/courses/cybersecurity/free-cybersecurity-course-no-experience",
  meta_title="Free Cybersecurity Course for Students With No Experience | CodePath",
  meta_desc="CodePath's Intro to Cybersecurity is free, virtual and open to all majors with no prerequisites: 10 weeks, about 4–9 hours a week.",
  crumbs=[("Courses", "https://www.codepath.org/courses"), ("Cybersecurity", "https://www.codepath.org/courses/cybersecurity"), ("Questions students ask", None)],
  h1="Is there a free cybersecurity course for students with no experience?",
  answer="Yes. CodePath's Intro to Cybersecurity (CYB101) is free, virtual and open to all majors, with no prerequisites. It runs 10 weeks at about 4–9 hours a week.",
  body=f"""    <h3>Who it's for</h3>
    <p>Students who are 18 or older and in the U.S. for the full course. You don't need to be a computer science major or have any security background.</p>
    <h3>How to apply</h3>
    <ol>
      <li>Start your application at <a href="{APPLY}">applications.codepath.org</a> and pick a cohort.</li>
      <li>Complete the application and submit the placement assessment.</li>
      <li>If you're admitted, confirm your spot.</li>
    </ol>""",
  side=("Facts at a glance", [("Cost", "Free"), ("Length", "10 weeks"), ("Time", "4–9 hrs/week"), ("Format", "Virtual, instructor-led"), ("Who", "All majors, 18+, U.S."), ("Prerequisites", "None"), ("Next term", "Spring 2027")]),
  faqs=cy_faqs,
  sources='Sources: <a href="https://www.codepath.org/courses-faq">CodePath Courses FAQ</a>; <a href="https://www.codepath.org/courses/cybersecurity">Cybersecurity course page</a>',
  extra_schema=[course_schema("Intro to Cybersecurity (CYB101)", "CYB101", "A free, 10-week, virtual cybersecurity course open to all majors, with no prerequisites.", "https://www.codepath.org/courses/cybersecurity", "4–9 hours per week for 10 weeks")],
  cta="Apply for Spring 2027")

lg_faqs = [("Is it really free?", "Yes. Courses are provided at no cost to students. CodePath is a nonprofit and publishes its financials and reports."),
           ("Who pays for it?", "CodePath is a nonprofit. Industry partners help cover the cost of the program, so students pay nothing."),
           ("How do I apply?", "Start an application at applications.codepath.org, complete it, and submit the placement assessment. If you're admitted, you confirm your spot.")]
NEW["04_new_page_is_codepath_legit"] = dict(
  slug="/about/is-codepath-legit",
  meta_title="Is CodePath Legit? Free Courses, Real Schools, Public Finances | CodePath",
  meta_desc="Yes. CodePath is a nonprofit with free, live courses and public financials. 65 schools run CodePath courses for credit, and students who finish earn a certificate.",
  crumbs=[("About", "https://www.codepath.org/about"), ("Questions students ask", None)],
  h1="Is CodePath legit?",
  answer="Yes. CodePath is a nonprofit with free, live courses and public finances. Students don't pay anything to take a course.",
  body="""    <div class="cp-cards">
      <div class="cp-card"><h4>Do real schools use it?</h4><ul><li>65 schools run CodePath courses for credit</li><li>576 Tech Fellows work on college campuses</li></ul><p class="cp-proof">Source: CodePath 2025 impact update</p></div>
      <div class="cp-card"><h4>Can I get in?</h4><ul><li>U.S. students 18+ in a CS or software-related program</li><li>Web Development and Cybersecurity are open to all majors</li></ul><p class="cp-proof">Source: CodePath Courses FAQ</p></div>
      <div class="cp-card"><h4>Does it lead anywhere?</h4><ul><li>Students who finish earn a CodePath certificate</li><li>2025 grads: $95K median first-year salary</li></ul><p class="cp-proof">Source: CodePath 2025 impact update</p></div>
    </div>""",
  side=None, faqs=lg_faqs,
  sources='Sources: <a href="https://www.codepath.org/courses-faq">CodePath Courses FAQ</a>; CodePath 2025 impact update; <a href="https://www.codepath.org/financials-reports">Financials &amp; Reports</a>',
  extra_schema=[{"@type": "Organization", "name": "CodePath", "url": "https://www.codepath.org"}],
  cta="See free courses for Spring 2027", cta_href="https://www.codepath.org/courses")

tip_faqs = [("Is it really free?", "Yes. Students pay $0. CodePath is a nonprofit, and its industry partners help cover the cost of the program."),
            ("Who can apply?", "Students who are 18 or older, in the U.S. for the full course, and in a computer science or software-related program, with some intro programming experience."),
            ("What will I practice?", "Data structures, algorithms and Python. You also do mock interviews for internship and full-time roles.")]
NEW["05_new_page_free_technical_interview_prep"] = dict(
  slug="/courses/tech-interview-prep/free-technical-interview-prep",
  meta_title="Free Technical Interview Prep for College Students | CodePath",
  meta_desc="CodePath's Technical Interview Prep is a free, 10-week online course for college students in CS or related majors, with an instructor, mock interviews and about 5–10 hours a week.",
  crumbs=[("Technical Interview Prep", "https://www.codepath.org/courses/tech-interview-prep"), ("Career insights", None)],
  h1="Free Technical Interview Prep for College Students",
  answer="CodePath's Technical Interview Prep is a free 10-week online course for college students in computer science or a related major. You get an instructor, mock interviews, and about 5 to 10 hours of work a week.",
  body="""    <p class="cp-glance" style="text-align:left"><strong>Course at a glance:</strong> 10 weeks · 5–10 hrs/wk · Virtual, instructor-led · $0</p>
    <h3>Which level is right for me?</h3>
    <div class="cp-levels">
      <div class="cp-level"><b>TIP101</b>For beginners</div>
      <div class="cp-level"><b>TIP102</b>For intermediate students</div>
      <div class="cp-level"><b>TIP103</b>For advanced students</div>
    </div>""",
  side=None, faqs=tip_faqs,
  sources='Sources: <a href="https://www.codepath.org/courses/tech-interview-prep">CodePath Technical Interview Prep course page</a>; <a href="https://www.codepath.org/courses-faq">CodePath Courses FAQ</a>. Related: How to land a software engineering internship · <a href="/about/is-codepath-legit">Is CodePath legit?</a>',
  extra_schema=[course_schema("Technical Interview Prep", "TIP101", "A free, 10-week, online technical interview prep course for college students in computer science or related majors, with an instructor and mock interviews.", "https://www.codepath.org/courses/tech-interview-prep", "5–10 hours per week for 10 weeks")],
  cta="Apply for Spring 2027")

for folder, p in NEW.items():
    crumbs = " › ".join((f'<a href="{u}">{esc(n)}</a>' if u else esc(n)) for n, u in p["crumbs"])
    main = f"""    <p class="cp-crumb">{crumbs}</p>
    <h1>{esc(p['h1'])}</h1>
    <div class="cp-answer"><p class="cp-answer-label">The short answer</p><p>{esc(p['answer'])}</p></div>
{p['body']}
    <h3>Common questions</h3>
{faq_html(p['faqs'])}
    <a class="cp-btn" href="{p.get('cta_href', APPLY)}">{esc(p['cta'])}</a>
    <p class="cp-src">{p['sources']} · Last updated: {CHECKED}</p>"""
    if p["side"]:
        inner = f"""  <div class="cp-grid">
    <div>
{main}
    </div>
    <aside class="cp-facts"><h4>{esc(p['side'][0])}</h4>{facts_table(p['side'][1])}</aside>
  </div>"""
    else:
        inner = main
    block = f"""<!-- New CodePath page. Suggested URL: https://www.codepath.org{p['slug']}
     HubSpot: create a website page from the site's standard template, then paste this into one Custom HTML module.
     Page title: {p['meta_title']}
     Meta description: {p['meta_desc']} -->
{CSS}
<main class="cp-geo">
{inner}
</main>
"""
    url = "https://www.codepath.org" + p["slug"]
    crumb_items = [("Home", "https://www.codepath.org")] + [(n, u or url) for n, u in p["crumbs"]]
    graph = [{"@type": "WebPage", "name": p["h1"], "url": url, "description": p["meta_desc"], "dateModified": "2026-11-27"},
             breadcrumb(crumb_items), faq_schema(p["faqs"])] + p["extra_schema"]
    hd = head(graph)
    seo = f"""# New page settings ({folder})
URL slug:          {p['slug']}
Page title tag:    {p['meta_title']}
Meta description:  {p['meta_desc']}
Body:              page_body.html (one Custom HTML module)
Head HTML:         head_schema.html
Before publishing: check every fact against the program fact template, then test the URL at
https://search.google.com/test/rich-results and https://validator.schema.org.
"""
    write(f"{folder}/page_body.html", block)
    write(f"{folder}/head_schema.html", hd)
    write(f"{folder}/page_settings.md", seo)
    write(f"previews/{folder}.html", preview(p["meta_title"], block, hd, "the site header and footer come from the HubSpot template."))

print("built", sorted(os.listdir(OUT)))
