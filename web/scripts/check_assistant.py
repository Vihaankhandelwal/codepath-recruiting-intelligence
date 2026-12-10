"""Routing check for the 'Ask the project' assistant.

Builds nothing itself: run `npm run build && npx vite preview --port 4173` first, then
`python3 scripts/check_assistant.py`. Each question must produce an answer whose first line contains the expected text.
Needs Playwright with a Chrome or Chromium install (set CHROME to its path if it isn't /usr/bin/google-chrome)."""
import os, sys
from playwright.sync_api import sync_playwright

CASES = [
    ("Is UC Riverside a target?", "University of California-Riverside"),
    ("Best schools in Texas?", "**Texas**"),
    ("California", "**California**"),
    ("Why is Northern Virginia #1?", "Northern Virginia Community College"),
    ("Tell me about Georgia State", "Georgia State University"),
    ("What does SJSU look like?", "San Jose State University"),
    ("Is FIU a partner?", "already a CodePath partner"),
    ("What are the metro clusters?", "Groups of 3+"),
    ("Best community colleges to target", "community college targets"),
    ("What is the mission list?", "mission-list"),
    ("How many colleges did you score?", "2,085 colleges scored"),
    ("How do we know the ranking works?", "Three checks"),
    ("How does the fit score work?", "The fit score"),
    ("What skills do employers want?", "most-requested skills"),
    ("What stops students from applying?", "doubts that stop"),
    ("Is there a clip about cost?", "Is it really free"),
    ("What did CodePath achieve in 2025?", "2025 impact report"),
    ("How is CodePath funded?", "Form 990"),
    ("Who founded CodePath?", "Michael Ellison"),
    ("Which partners does CodePath have?", "15 current CodePath partners"),
    ("What is the outreach test plan?", "holdout plan"),
    ("What are the limitations?", "Only 15 current CodePath partners"),
    ("What did the survey find?", "SJSU student survey"),
    ("What are CodePath's weaknesses?", "Weaknesses"),
    ("How visible is CodePath in ChatGPT and Gemini?", "Week 2 audit"),
    ("What did the SEO audit find?", "Semrush"),
    ("How does CodePath compare to Forage?", "closest peers"),
    ("What's wrong with the website?", "Nov 4, 2026"),
    ("What creators should CodePath partner with?", "creator picks"),
    ("How can CodePath get on Wikipedia?", "Wikipedia article"),
    ("Is CodePath legit?", "Yes. Here is the evidence"),
    ("What is the 10-hub plan?", "optimal set of **10 new partners"),
    ("Plan the next 20 partners", "optimal set of **20 new partners"),
    ("Which employers could sponsor the hubs?", "Employer sponsors near"),
    ("When should CodePath post on TikTok?", "cadence"),
    ("What did the team do each week?", "Fall 2026"),
    ("Write a pitch email to UC Riverside", "ready-to-send email"),
    ("asdfgh qwerty", "I don't have an answer"),
]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
    pg = b.new_page(); pg.goto(os.environ.get("SITE", "http://localhost:4173/")); pg.wait_for_timeout(800)
    bad = 0
    for q, want in CASES:
        first = pg.evaluate("q => window.__ask(q).text[0]", q)
        ok = want in first
        bad += not ok
        print(("PASS " if ok else "FAIL ") + q + ("" if ok else f"\n     got: {first[:120]}"))
    b.close()
print(f"{len(CASES) - bad} of {len(CASES)} questions routed correctly")
sys.exit(1 if bad else 0)
