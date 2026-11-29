"""Website checker: each Week 8 problem is caught on a fixture page, and a clean page passes."""
import datetime as dt

import site_check as sc

TODAY = dt.date(2026, 11, 29)


def issues(html, name="Courses", url="https://www.codepath.org/courses"):
    return sc.page_issues(name, url, html, TODAY)


def test_dead_apply_buttons_are_flagged_working_ones_are_not():
    i, _, _ = issues('<a href="">Apply for Spring 2027</a><a href="#">Join Us</a>'
                     '<a href="https://applications.codepath.org/">Apply Now</a><a href="">Read more</a>')
    dead = [x for x in i if x["check"] == "dead_apply_link"]
    assert len(dead) == 2 and all(x["severity"] == "high" for x in dead)
    i, _, _ = issues('<a href="#">Who can apply for your courses?</a><a href="#">How do I apply</a>')   # FAQ toggles
    assert not [x for x in i if x["check"] == "dead_apply_link"]


def test_past_terms_are_stale_but_current_ones_and_news_pages_are_not():
    i, _, _ = issues("<p>Eligibility: enrolled in Fall 2026.</p><p>Apply for Spring 2027.</p>")
    assert [x["detail"] for x in i if x["check"] == "stale_term"] == ['mentions "Fall 2026", while the page is already on a later term']
    i, _, _ = issues("<p>Fall 2025 eligibility</p>")
    assert "already ended" in [x for x in i if x["check"] == "stale_term"][0]["detail"]
    i, _, _ = issues("<p>Classes for Fall 2026 meet Wednesdays.</p>")      # current term alone is fine
    assert not [x for x in i if x["check"] == "stale_term"]
    i, _, _ = issues("<p>Fall 2025 cohort recap</p>", url="https://www.codepath.org/news/recap")
    assert not [x for x in i if x["check"] == "stale_term"]


def test_internal_labels_and_misspelling():
    i, _, _ = issues("<h1>OneApp Funnel Application</h1><p>past Codepath course completers</p><p>CodePath</p>")
    assert {x["detail"].split('"')[1] for x in i if x["check"] == "internal_label"} == {"OneApp Funnel", "Codepath"}


def test_number_mismatch_across_pages():
    _, home, _ = issues("<p>Alumni earn $25K more than peers. 40,000+ students.</p>", "Home", "https://www.codepath.org/")
    _, impact, _ = issues("<p>A $20K premium over peers. 40,000+ students.</p>", "Impact", "https://www.codepath.org/impact")
    m = sc.mismatches({"Home": home, "Impact": impact})
    assert len(m) == 1 and "salary premium" in m[0]["detail"]  # students served agrees, so only one mismatch


def test_full_run_offline_collects_links_and_reports_missing_pages(tmp_path):
    (tmp_path / "Home.html").write_text('<a href="/courses">Courses</a><a href="https://other.org">x</a>')
    seen = []

    def fetch(url, head=False):
        seen.append((url, head))
        if url == sc.PAGES["Home"]:
            return 200, (tmp_path / "Home.html").read_text()
        return (404, "") if not head else (200, "")
    out, status = sc.run(fetch, TODAY)
    assert status["Home"] == 200
    assert sum(1 for x in out if x["check"] == "broken_link") == len(sc.PAGES) - 1   # every other page 404s
    assert not any("other.org" in u for u, _ in seen)                                # only codepath links are checked
