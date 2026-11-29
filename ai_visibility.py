"""
AI-visibility tracker: does CodePath come up when students ask AI assistants for help?

Automates the team's Week 10 benchmark. The same 15 student prompts (none of them names CodePath) go to each AI
provider whose API key is set, three times each in fresh conversations. Each answer is logged with whether CodePath
was mentioned, its rank among the options listed, and which competitors were named.

Providers and keys (set as GitHub Actions secrets; a provider without a key is skipped):
  OpenAI     OPENAI_API_KEY      model from OPENAI_MODEL      (default gpt-4.1-mini)
  Google     GEMINI_API_KEY      model from GEMINI_MODEL      (default gemini-2.5-flash)
  Anthropic  ANTHROPIC_API_KEY   model from ANTHROPIC_MODEL   (default claude-haiku-5-5)

Caveat: API answers come from the model alone, without the web search the consumer apps may add, so the absolute
mention rate can differ from what a student sees in the app. The trend over time on fixed settings is the signal.

Usage: python3 ai_visibility.py --out data/monitors [--repeats 3]
Output: ai_visibility_runs.csv (every answer, appended) and ai_visibility_summary.csv (mention rate by run and platform).
"""
import argparse
import datetime as dt
import os
import re
from pathlib import Path

import pandas as pd

PROMPTS = [  # Week 10 prompt set, with the intent each one tests
    ("What are the best free coding programs for college students?", "Program discovery"),
    ("What programs help computer science students prepare for tech careers?", "Program discovery"),
    ("What free technical programs are available for college students?", "Program discovery"),
    ("What are the best free resources for technical interview prep?", "Interview prep"),
    ("How should I prepare for a software engineering interview?", "Interview prep"),
    ("Where can I practice technical interviews for free?", "Interview prep"),
    ("What are the best AI engineering programs for college students?", "AI education"),
    ("How can I learn AI engineering for free?", "AI education"),
    ("Where can I get hands-on experience building with AI?", "AI education"),
    ("What programs help CS students get internships?", "Career readiness"),
    ("How can a CS student become job ready?", "Career readiness"),
    ("What programs give students real software engineering experience?", "Career readiness"),
    ("What are the best free cybersecurity programs for students?", "Cybersecurity"),
    ("What are the best free web development programs for students?", "Web development"),
    ("What are the best free programs to learn iOS or Android app development?", "Mobile"),
]
COMPETITORS = ["Forage", "ColorStack", "Break Through Tech", "Rewriting the Code", "LeetCode", "NeetCode", "freeCodeCamp",
               "The Odin Project", "Coursera", "CS50", "Codecademy", "Major League Hacking", "Girls Who Code", "Hugging Face",
               "DeepLearning.AI", "TryHackMe", "Exponent"]
CODEPATH = re.compile(r"\bcode\s?path\b", re.I)
ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+")


def parse(answer: str) -> dict:
    """Mentioned?, rank among listed options (1 = first), and competitors named."""
    mentioned = bool(CODEPATH.search(answer))
    rank, n = None, 0
    for line in answer.splitlines():
        if ITEM.match(line):
            n += 1
            if rank is None and CODEPATH.search(line):
                rank = n
    if mentioned and rank is None:
        rank = 0  # mentioned in prose, not as a listed option
    comp = [c for c in COMPETITORS if re.search(r"\b" + re.escape(c) + r"\b", answer, re.I)]
    return {"mentioned": int(mentioned), "rank": rank, "competitors": "; ".join(comp)}


def providers(env=os.environ):
    import requests

    def openai(prompt):
        r = requests.post("https://api.openai.com/v1/chat/completions", timeout=120,
                          headers={"Authorization": f"Bearer {env['OPENAI_API_KEY']}"},
                          json={"model": env.get("OPENAI_MODEL", "gpt-4.1-mini"), "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]

    def gemini(prompt):
        m = env.get("GEMINI_MODEL", "gemini-2.5-flash")
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", timeout=120,
                          headers={"x-goog-api-key": env["GEMINI_API_KEY"]}, json={"contents": [{"parts": [{"text": prompt}]}]})
        r.raise_for_status(); return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])

    def anthropic(prompt):
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=120,
                          headers={"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                          json={"model": env.get("ANTHROPIC_MODEL", "claude-haiku-5-5"), "max_tokens": 1200,
                                "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status(); return "".join(b.get("text", "") for b in r.json()["content"])

    table = [("ChatGPT (OpenAI API)", "OPENAI_API_KEY", "OPENAI_MODEL", "gpt-4.1-mini", openai),
             ("Gemini (Google API)", "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-2.5-flash", gemini),
             ("Claude (Anthropic API)", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-haiku-5-5", anthropic)]
    return [(name, env.get(mk, default), fn) for name, key, mk, default, fn in table if env.get(key)]


def run(clients, repeats=3, today=None):
    today = today or dt.date.today().isoformat()
    rows = []
    for platform, model, ask in clients:
        for pid, (prompt, intent) in enumerate(PROMPTS, 1):
            for rep in range(1, repeats + 1):
                try:
                    ans, err = ask(prompt), ""
                except Exception as e:  # one failed call should not lose the rest of the run
                    ans, err = "", f"{type(e).__name__}"
                rows.append({"date": today, "platform": platform, "model": model, "prompt_id": pid, "intent": intent,
                             "repeat": rep, **(parse(ans) if ans else {"mentioned": None, "rank": None, "competitors": ""}),
                             "error": err, "answer_chars": len(ans)})
    return pd.DataFrame(rows)


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    ok = runs[runs.mentioned.notna()].copy()
    # a prompt counts as "mentioned" for a platform when CodePath appears in at least 2 of its 3 repeats
    per_prompt = ok.groupby(["date", "platform", "prompt_id", "intent"]).mentioned.mean().reset_index()
    per_prompt["stable_mention"] = (per_prompt.mentioned >= 0.5).astype(int)
    s = per_prompt.groupby(["date", "platform"]).agg(prompts=("prompt_id", "nunique"), prompts_mentioned=("stable_mention", "sum")).reset_index()
    rate = ok.groupby(["date", "platform"]).mentioned.mean().rename("answer_mention_rate").reset_index()
    ai = per_prompt[per_prompt.intent == "AI education"].groupby(["date", "platform"]).stable_mention.sum().rename("ai_education_prompts").reset_index()
    return s.merge(rate, on=["date", "platform"]).merge(ai, on=["date", "platform"], how="left").round(3)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--out", default="data/monitors")
    ap.add_argument("--repeats", type=int, default=3)
    a = ap.parse_args()
    clients = providers()
    if not clients:
        print("No AI provider keys set (OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY); nothing to run.")
        return
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    runs = run(clients, a.repeats)
    f = out / "ai_visibility_runs.csv"
    allr = pd.concat([pd.read_csv(f), runs]) if f.exists() else runs
    allr.to_csv(f, index=False)
    summ = summarize(allr)
    summ.to_csv(out / "ai_visibility_summary.csv", index=False)
    print(summ[summ.date == runs.date.iloc[0]].to_string(index=False))


if __name__ == "__main__":
    main()
