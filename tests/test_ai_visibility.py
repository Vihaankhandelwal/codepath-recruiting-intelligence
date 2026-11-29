"""AI-visibility tracker: answer parsing and the run/summary logic, with fake providers (no API calls)."""
import ai_visibility as av


def test_parse_rank_mentions_and_competitors():
    ans = "Here are options:\n1. **LeetCode** for practice\n2. **CodePath** - free courses\n- Forage simulations"
    p = av.parse(ans)
    assert p == {"mentioned": 1, "rank": 2, "competitors": "Forage; LeetCode"}
    assert av.parse("Try Code Path, a nonprofit.")["rank"] == 0       # prose mention, not a listed option
    assert av.parse("1. CS50\n2. freeCodeCamp")["mentioned"] == 0


def test_run_and_summary_with_fake_providers():
    always = ("Fake A", "m1", lambda p: "1. CodePath\n2. Forage")
    never = ("Fake B", "m2", lambda p: "1. LeetCode")
    flaky_calls = {"n": 0}

    def flaky(p):
        flaky_calls["n"] += 1
        if flaky_calls["n"] % 3 == 0:
            raise TimeoutError
        return "CodePath is great" if "AI" in p else "nothing"
    runs = av.run([always, never, ("Fake C", "m3", flaky)], repeats=3, today="2026-11-29")
    assert len(runs) == 3 * len(av.PROMPTS) * 3
    assert runs[runs.platform == "Fake C"].error.eq("TimeoutError").sum() == len(av.PROMPTS)  # failures logged, not fatal
    s = av.summarize(runs).set_index("platform")
    assert s.loc["Fake A", "prompts_mentioned"] == len(av.PROMPTS) and s.loc["Fake A", "answer_mention_rate"] == 1
    assert s.loc["Fake B", "prompts_mentioned"] == 0
    assert s.loc["Fake C", "ai_education_prompts"] == 3   # all 3 AI-education prompts contain "AI"


def test_no_keys_means_no_providers():
    assert av.providers(env={}) == []
