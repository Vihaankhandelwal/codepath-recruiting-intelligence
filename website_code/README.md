# CodePath website code: Vihaan's Week 11 changes

Exact code for every website change and mock-up in Vihaan's section of the Week 11 deck.
codepath.org runs on HubSpot, so every file is ready to paste into the HubSpot page editor.

| Folder | What it changes | Files |
|---|---|---|
| 01_cybersecurity_course_page | /courses/cybersecurity: hero line, answer block, 6-question FAQ, schema | text_changes.md, answer_block_and_faq.html, head_schema.html |
| 02_applied_ai_course_page | /courses/applied-ai-engineering: same changes | same three files |
| 03_new_page_free_cybersecurity_course | New page: "Is there a free cybersecurity course for students with no experience?" | page_body.html, head_schema.html, page_settings.md |
| 04_new_page_is_codepath_legit | New page: "Is CodePath legit?" (designed with the team) | same |
| 05_new_page_free_technical_interview_prep | New page: "Free technical interview prep for college students" (designed with the team) | same |
| 06_swot_fix_list.md | CTA label, 404 login link, iOS/Android status | text edits only |
| previews/ | Each block or page on its own, to open in a browser, with desktop and phone screenshots | .html, .png |
| videos/ | Scroll-throughs of the live Applied AI page and of our version, email mock-up #2 in Beehiiv, and the Recruiting Intelligence demo | .mp4 (and the .html they were recorded from) |
| tools/ | build.py writes the previews; test.py checks HTML, JSON-LD and that schema answers match the page; clicktest.js opens every FAQ row | .py, .js |

## How to install in HubSpot
1. **Text edits** (hero line, "Course at a glance", CTA labels): edit the text in the page editor, word for word from text_changes.md or 06_swot_fix_list.md.
2. **Answer block, FAQ and new page bodies**: add a "Custom HTML" module (or a Rich text module in source view) and paste the .html file.
   All styles are scoped to `.cp-geo`, so nothing else on the page changes. Fonts come from the site theme.
3. **Schema**: page editor > Settings > Advanced > "Head HTML", paste head_schema.html.
4. **New pages**: create the page from the site's standard template, set the URL slug, title tag and meta description from page_settings.md.
5. After publishing, test each URL at https://search.google.com/test/rich-results and https://validator.schema.org.

## What was tested (November 27, 2026)
- Every .html file parses with no HTML errors (html5lib).
- Every schema block is valid JSON-LD, and every FAQ answer in the schema matches the visible text on the page word for word, which Google requires.
- All 5 previews render on desktop (1400 px) and phone (390 px) widths in Chrome; every FAQ row opens and closes when clicked.
- The Cybersecurity block was injected into the live codepath.org/courses/cybersecurity page in a browser (not published) and displays in the site's own fonts without breaking the layout.
- Every link returns HTTP 200: applications.codepath.org, /about, /courses, /courses-faq, /courses/cybersecurity, /courses/applied-ai-engineering, /courses/tech-interview-prep, /financials-reports.
- Facts were rechecked against codepath.org/courses-faq and the course pages.

## Needs CodePath before publishing
- The Spring 2027 application deadline (placeholder in each "When is the deadline?" answer).
- Confirm the 2025 impact update figures on the legit page: 65 for-credit schools, 576 Tech Fellows, $95K median first-year salary.
- The internship guide link on the interview prep page, once that page exists.

Note: since August 2023 Google shows FAQ rich results only for government and health sites, so the schema makes the facts
machine-readable for AI tools and search; it will not create a special FAQ snippet.
