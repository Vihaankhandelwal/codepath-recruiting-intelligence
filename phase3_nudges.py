"""
Phase 3 ("How to deliver it"): reminder planner + A/B test kit.

Runs on CodePath's application data once shared; until then it runs on demo data
(--demo) so the team can see every output. Input columns are documented in
templates/applicants_template.csv. Only hashed applicant IDs are used; no names,
emails or other personal data are needed by this script (the email tool keeps those).

What it does
  1. plan   - who should get which reminder today, from where each applicant stopped in the
              funnel (started -> submitted -> assessment -> admitted -> enrolled), with send caps.
  2. assign - stable 50/50 (or k-way) test assignment from a hash of the applicant ID, so a
              person always lands in the same group even if the script reruns.
  3. size   - how many applicants a test needs to detect a given lift (two-proportion power).
  4. analyze- test readout: lift, 95% CI, p-value, Bayesian P(variant beats control),
              plus a guardrail on unsubscribes. Says "keep testing" until the sample is reached.

Usage
  python3 phase3_nudges.py --demo --out data/phase3/
  python3 phase3_nudges.py --applicants applicants.csv --today 2027-01-12 --deadline 2027-02-01 --out data/phase3/
  python3 phase3_nudges.py --size --base 0.30 --lift 0.05
  python3 phase3_nudges.py --analyze results.csv      # columns: group, sent, converted, unsubscribed
"""
import argparse
import hashlib
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import validate

STAGES = ["started_at", "submitted_at", "assessment_at", "admitted_at", "enrolled_at"]

# Each rule: (id, stage the applicant is stuck at, days since that stage, message, link to asset)
RULES = [
    ("finish_app", "started_at", 3, "Finish your application (about 10 minutes left)", "Email: finish-application"),
    ("finish_app_2", "started_at", 10, "Your saved application is waiting", "Email: finish-application-2"),
    ("do_assessment", "submitted_at", 2, "Next step: the placement assessment", "Email: assessment-how-to"),
    ("do_assessment_2", "submitted_at", 7, "Only applications with the assessment are reviewed", "Email: assessment-last-call"),
    ("confirm_spot", "admitted_at", 2, "You're in. Confirm your spot", "Email: confirm-spot"),
]
DEADLINE_RULES = [(7, "deadline_7", "One week left to apply"), (2, "deadline_2", "Applications close in 2 days")]
MIN_GAP_DAYS = 2        # never more than one reminder every 2 days per applicant
MAX_PER_TERM = 5        # and at most 5 reminders per term


def stage_of(r) -> str:
    last = "none"
    for s in STAGES:
        if pd.notna(r[s]):
            last = s
    return last


def plan(app: pd.DataFrame, today: pd.Timestamp, deadline: pd.Timestamp, sent: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return today's reminder list: one row per applicant who should get a message."""
    sent = sent if sent is not None else pd.DataFrame(columns=["applicant_id", "rule_id", "sent_at"])
    sent = sent.assign(sent_at=pd.to_datetime(sent["sent_at"]))
    last_sent = sent.groupby("applicant_id")["sent_at"].max()
    n_sent = sent.groupby("applicant_id").size()
    got = set(zip(sent.applicant_id, sent.rule_id))
    rows = []
    for s in STAGES:
        if s not in app.columns:
            app = app.assign(**{s: pd.NaT})
    for r in app.itertuples(index=False):
        r = r._asdict()
        st = stage_of(r)
        if st in ("none", "enrolled_at") or r.get("unsubscribed", 0) == 1:
            continue
        if n_sent.get(r["applicant_id"], 0) >= MAX_PER_TERM:
            continue
        ls = last_sent.get(r["applicant_id"])
        if ls is not None and (today - ls).days < MIN_GAP_DAYS:
            continue
        days = (today - pd.Timestamp(r[st])).days
        if days < 0:
            continue
        pick = None
        # Deadline reminders go to anyone who hasn't submitted yet
        if st == "started_at":
            for d, rid, msg in DEADLINE_RULES:
                if 0 <= (deadline - today).days <= d and (r["applicant_id"], rid) not in got:
                    pick = (rid, msg, "Email: deadline"); break
        if pick is None:
            for rid, stage, after, msg, asset in sorted(RULES, key=lambda x: -x[2]):
                if stage == st and days >= after and (r["applicant_id"], rid) not in got:
                    pick = (rid, msg, asset); break
        if pick:
            rows.append({"applicant_id": r["applicant_id"], "stuck_at": st.replace("_at", ""), "days_stuck": days,
                         "rule_id": pick[0], "message": pick[1], "asset": pick[2],
                         "test_group": assign(r["applicant_id"], pick[0])})
    return pd.DataFrame(rows, columns=["applicant_id", "stuck_at", "days_stuck", "rule_id", "message", "asset", "test_group"])


EMAILS = Path(__file__).resolve().parent / "templates/reminder_emails.csv"


def attach_email(todays: pd.DataFrame, emails_path=EMAILS) -> pd.DataFrame:
    """Add the subject line each applicant gets. The test variant is used only for rules that
    have one; everyone else gets the control email, whatever their test group."""
    if todays.empty or not Path(emails_path).exists():
        return todays.assign(email_variant=None, subject=None)
    em = pd.read_csv(emails_path)
    has_variant = set(em.loc[em.variant == "variant", "rule_id"])
    variant = [("variant" if (r in has_variant and g == "variant") else "control") for r, g in zip(todays.rule_id, todays.test_group)]
    out = todays.assign(email_variant=variant)
    return out.merge(em[["rule_id", "variant", "subject"]].rename(columns={"variant": "email_variant"}),
                     on=["rule_id", "email_variant"], how="left")


def assign(applicant_id: str, test: str, groups=("control", "variant")) -> str:
    """Deterministic assignment: same applicant + same test always gives the same group."""
    h = int(hashlib.sha256(f"{test}:{applicant_id}".encode()).hexdigest(), 16)
    return groups[h % len(groups)]


def sample_size(base: float, lift_abs: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Applicants needed per group to detect an absolute lift (two-sided two-proportion z-test)."""
    p1, p2 = base, base + lift_abs
    pbar = (p1 + p2) / 2
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    n = (za * sqrt(2 * pbar * (1 - pbar)) + zb * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / lift_abs ** 2
    return int(np.ceil(n))


def fmt_p(p: float) -> str:
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def analyze(res: pd.DataFrame, base_group="control", needed: int | None = None, seed: int = 0) -> pd.DataFrame:
    """Readout per variant vs control: lift, 95% CI, p-value, P(beats control), unsubscribe guardrail."""
    rng = np.random.default_rng(seed)
    c = res.set_index("group").loc[base_group]
    out = []
    for g, r in res.set_index("group").iterrows():
        if g == base_group:
            continue
        p1, p2 = c.converted / c.sent, r.converted / r.sent
        se = sqrt(p1 * (1 - p1) / c.sent + p2 * (1 - p2) / r.sent)
        pooled = (c.converted + r.converted) / (c.sent + r.sent)
        if 0 < pooled < 1:
            z = (p2 - p1) / sqrt(pooled * (1 - pooled) * (1 / c.sent + 1 / r.sent))
            pval = 2 * stats.norm.sf(abs(z))
        else:                       # everyone or no one converted in both groups: no difference to test
            pval = 1.0
        a = rng.beta(1 + c.converted, 1 + c.sent - c.converted, 50000)
        b = rng.beta(1 + r.converted, 1 + r.sent - r.converted, 50000)
        unsub_c, unsub_v = c.get("unsubscribed", 0) / c.sent, r.get("unsubscribed", 0) / r.sent
        enough = needed is None or min(c.sent, r.sent) >= needed
        guard_ok = unsub_v <= unsub_c + 0.005
        if not enough:
            call = "keep testing (sample not reached)"
        elif not guard_ok:
            call = "stop: unsubscribes up"
        elif pval < 0.05 and p2 > p1:
            call = "ship variant"
        elif pval < 0.05:
            call = "keep control"
        else:
            call = "no clear difference: keep control"
        out.append({"variant": g, "control_rate": round(p1, 4), "variant_rate": round(p2, 4),
                    "lift_pts": round((p2 - p1) * 100, 2), "ci95_low_pts": round((p2 - p1 - 1.96 * se) * 100, 2),
                    "ci95_high_pts": round((p2 - p1 + 1.96 * se) * 100, 2), "p_value": fmt_p(pval),
                    "p_beats_control": round(float((b > a).mean()), 3),
                    "unsub_control": round(unsub_c, 4), "unsub_variant": round(unsub_v, 4), "call": call})
    return pd.DataFrame(out)


def demo_applicants(n=4000, seed=0, today=pd.Timestamp("2027-01-12")):
    """Synthetic funnel shaped like typical application data (no real people)."""
    rng = np.random.default_rng(seed)
    start = today - pd.to_timedelta(rng.integers(0, 45, n), unit="D")
    df = pd.DataFrame({"applicant_id": [hashlib.sha256(f"demo{i}".encode()).hexdigest()[:12] for i in range(n)],
                       "course": rng.choice(["AI110", "CYB101", "TIP101", "WEB101"], n),
                       "source_channel": rng.choice(["email", "instagram", "tech_fellow", "career_center", "organic_search"], n),
                       "started_at": start})
    prev = df["started_at"]
    for s, p in zip(STAGES[1:], [0.55, 0.7, 0.6, 0.8]):
        ok = (rng.random(n) < p) & prev.notna()
        t = prev + pd.to_timedelta(rng.integers(1, 12, n), unit="D")
        df[s] = t.where(ok & (t <= today))
        prev = df[s]
    df["unsubscribed"] = (rng.random(n) < 0.02).astype(int)
    return df


def simulate_check(reps=2000, n=1500, base=0.30, lift=0.05, seed=1):
    """Check the test kit: false-alarm rate when nothing changes, and power when the lift is real."""
    rng = np.random.default_rng(seed)
    def run(effect):
        hits = 0
        for _ in range(reps):
            a, b = rng.binomial(n, base), rng.binomial(n, base + effect)
            pooled = (a + b) / (2 * n)
            z = (b / n - a / n) / sqrt(pooled * (1 - pooled) * 2 / n)
            hits += 2 * (1 - stats.norm.cdf(abs(z))) < 0.05
        return hits / reps
    return {"false_alarm_rate": run(0.0), "power_at_planned_n": run(lift)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--applicants"); ap.add_argument("--sent")
    ap.add_argument("--today"); ap.add_argument("--deadline")
    ap.add_argument("--out", default="data/phase3/")
    ap.add_argument("--size", action="store_true"); ap.add_argument("--base", type=float, default=0.30)
    ap.add_argument("--lift", type=float, default=0.05)
    ap.add_argument("--analyze")
    a = ap.parse_args()

    if a.size:
        print(f"Applicants needed per group: {sample_size(a.base, a.lift):,} (base {a.base:.0%}, lift +{a.lift * 100:.0f} pts)")
        return
    if a.analyze:
        print(analyze(validate.test_results(a.analyze)).to_string(index=False)); return

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tag = "demo_" if a.demo else ""
    if a.demo:
        today, deadline = pd.Timestamp("2027-01-12"), pd.Timestamp("2027-01-18")
        app = demo_applicants(today=today)
    else:
        today, deadline = pd.Timestamp(a.today), pd.Timestamp(a.deadline)
        if not (a.applicants and a.today and a.deadline):
            ap.error("--applicants, --today and --deadline are all needed (or use --demo)")
        app = validate.applicants(a.applicants, today=today)
    sent = validate.sent(a.sent, today=today) if a.sent else None

    funnel = pd.DataFrame({"stage": [s.replace("_at", "") for s in STAGES],
                           "applicants": [int(app[s].notna().sum()) for s in STAGES]})
    funnel["share_of_started"] = (funnel.applicants / max(funnel.applicants.iloc[0], 1)).round(3)
    funnel["step_conversion"] = (funnel.applicants / funnel.applicants.shift(1)).round(3)
    funnel.to_csv(out / f"{tag}funnel.csv", index=False)
    todays = attach_email(plan(app, today, deadline, sent))
    todays.to_csv(out / f"{tag}reminders_today.csv", index=False)
    n_need = sample_size(0.55, 0.05)
    pd.DataFrame([{"test": "finish_app reminder wording", "metric": "started -> submitted", "base_rate": 0.55,
                   "min_lift_pts": 5, "per_group": n_need, "total": 2 * n_need}]).to_csv(out / f"{tag}test_plan.csv", index=False)
    chk = simulate_check()
    pd.DataFrame([chk]).to_csv(out / f"{tag}test_kit_check.csv", index=False)
    if a.demo:
        demo_res = pd.DataFrame({"group": ["control", "variant"], "sent": [n_need, n_need],
                                 "converted": [int(0.55 * n_need), int(0.61 * n_need)], "unsubscribed": [12, 14]})
        analyze(demo_res, needed=n_need).to_csv(out / f"{tag}test_readout.csv", index=False)
    print("Funnel:\n", funnel.to_string(index=False))
    print(f"\nReminders to send today ({today.date()}): {len(todays):,}")
    if len(todays):
        print(todays.groupby(["rule_id", "test_group"]).size().unstack(fill_value=0).to_string())
    print(f"\nTest plan: {n_need:,} per group to detect +5 pts on a 55% step")
    print(f"Test kit check (2,000 simulated tests): false alarms {chk['false_alarm_rate']:.1%}, power {chk['power_at_planned_n']:.0%}")


if __name__ == "__main__":
    try:
        main()
    except validate.InputError as e:
        raise SystemExit(f"Input check failed. Nothing was written.\n{e}")
