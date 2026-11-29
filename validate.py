"""
Input checks for CodePath's own files (Phase 3 and Phase 4).

Every loader here reads a CSV, checks it, and either returns a clean table or stops with a
plain-English list of every problem found, so a bad export fails loudly instead of quietly
producing wrong numbers. Checks:
  - required columns are present (extra columns are allowed and ignored)
  - no personal data: refuses columns like email/name/phone and any value that looks like an
    email address or phone number (these scripts only need hashed IDs)
  - IDs are present and, where they should be, unique
  - dates parse, are not in the future, and funnel stages happen in order
  - 0/1 columns are 0/1, counts are whole and non-negative, converted <= sent
  - test results have a control group; holdout results have both arms

Also checks the inputs of the extended modules (choice survey answers, reminder pilot, weekly
outreach panel, website logs, course activity, outcomes, demand history, clip performance).

Run on its own to check a file before sharing it:
  python3 validate.py applicants  path/to/applicants.csv
  python3 validate.py touchpoints path/to/touchpoints.csv
"""
import re
import sys

import pandas as pd

STAGES = ["started_at", "submitted_at", "assessment_at", "admitted_at", "enrolled_at"]
PII_COLUMNS = re.compile(r"(^|_)(e-?mail|first_?name|last_?name|full_?name|name|phone|mobile|address|dob|birth|ssn)($|_)", re.I)
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I)
PHONE = re.compile(r"^\+?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}$")
KNOWN_CHANNELS = {"email", "instagram", "tiktok", "youtube", "linkedin", "tech_fellow", "career_center", "edu_kit",
                  "partner_school", "organic_search", "ai_answer", "referral", "event", "paid_search", "other"}


class InputError(ValueError):
    def __init__(self, what, problems):
        self.problems = problems
        super().__init__(f"{what}: {len(problems)} problem(s)\n  - " + "\n  - ".join(problems))


def _read(path_or_df):
    if isinstance(path_or_df, pd.DataFrame):
        return path_or_df.copy()
    return pd.read_csv(path_or_df, dtype=str, keep_default_na=True)


def _common(df, required, id_col, problems, unique_id=False):
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in required if c not in df.columns]
    if missing:
        problems.append(f"missing column(s): {', '.join(missing)}")
    pii = [c for c in df.columns if PII_COLUMNS.search(c) and c not in required]
    if pii:
        problems.append(f"personal-data column(s) not allowed, remove before sharing: {', '.join(pii)}")
    for c in df.columns:
        s = df[c].dropna().astype(str)
        if len(s) and (s.str.contains(EMAIL).any() or s.str.strip().str.match(PHONE).mean() > 0.5):
            problems.append(f"column '{c}' looks like it holds emails or phone numbers; use hashed IDs only")
    if len(df) == 0:
        problems.append("file has no rows")
    if id_col in df.columns:
        blank = df[id_col].isna() | (df[id_col].astype(str).str.strip() == "")
        if blank.any():
            problems.append(f"{int(blank.sum())} row(s) with a blank {id_col}")
        if unique_id and df[id_col].duplicated().any():
            problems.append(f"{int(df[id_col].duplicated().sum())} duplicate {id_col}(s); one row per {id_col} expected")


def _dates(df, cols, problems, today=None):
    today = pd.Timestamp(today) if today is not None else pd.Timestamp.today().normalize()
    for c in cols:
        if c not in df.columns:
            continue
        raw = df[c]
        parsed = pd.to_datetime(raw, errors="coerce", format="mixed")
        bad = raw.notna() & (raw.astype(str).str.strip() != "") & parsed.isna()
        if bad.any():
            problems.append(f"{int(bad.sum())} unreadable date(s) in {c}, e.g. '{raw[bad].iloc[0]}' (use YYYY-MM-DD)")
        future = parsed > today + pd.Timedelta(days=1)
        if future.any():
            problems.append(f"{int(future.sum())} date(s) in {c} are after {today.date()}")
        df[c] = parsed


def _binary(df, col, problems, required=True):
    if col not in df.columns:
        if not required:
            df[col] = 0
        return
    v = pd.to_numeric(df[col].fillna(0), errors="coerce")
    if v.isna().any() or not v.isin([0, 1]).all():
        problems.append(f"{col} must be 0 or 1")
    df[col] = v.fillna(0).astype(int)


def _counts(df, cols, problems):
    for c in cols:
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce")
        if v.isna().any() or (v < 0).any() or (v % 1 != 0).any():
            problems.append(f"{c} must be whole numbers 0 or more")
        df[c] = v


def applicants(src, today=None):
    df, p = _read(src), []
    _common(df, ["applicant_id", "started_at"], "applicant_id", p, unique_id=True)
    for s in STAGES:
        if s not in df.columns:
            df[s] = None
    _dates(df, STAGES, p, today)
    _binary(df, "unsubscribed", p, required=False)
    if not p:
        for a, b in zip(STAGES[:-1], STAGES[1:]):
            skipped = df[b].notna() & df[a].isna()
            backwards = df[b].notna() & df[a].notna() & (df[b] < df[a])
            if skipped.any():
                p.append(f"{int(skipped.sum())} applicant(s) have {b} but no {a}")
            if backwards.any():
                p.append(f"{int(backwards.sum())} applicant(s) have {b} before {a}")
    if p:
        raise InputError("applicants file", p)
    return df


def sent(src, today=None):
    df, p = _read(src), []
    _common(df, ["applicant_id", "rule_id", "sent_at"], "applicant_id", p)
    _dates(df, ["sent_at"], p, today)
    if p:
        raise InputError("reminders-sent file", p)
    return df


def test_results(src):
    df, p = _read(src), []
    _common(df, ["group", "sent", "converted"], "group", p, unique_id=True)
    _counts(df, ["sent", "converted", "unsubscribed"], p)
    if "unsubscribed" not in df.columns:
        df["unsubscribed"] = 0
    if not p:
        if "control" not in set(df["group"]):
            p.append("no row with group = control")
        if len(df) < 2:
            p.append("need control plus at least one variant")
        if (df["sent"] == 0).any():
            p.append("a group has sent = 0")
        if (df["converted"] > df["sent"]).any() or (df["unsubscribed"] > df["sent"]).any():
            p.append("converted / unsubscribed cannot be more than sent")
    if p:
        raise InputError("test results file", p)
    return df


def touchpoints(src, today=None, warn=print):
    df, p = _read(src), []
    _common(df, ["applicant_id", "timestamp", "channel", "enrolled"], "applicant_id", p)
    _dates(df, ["timestamp"], p, today)
    _binary(df, "enrolled", p)
    if not p:
        if df["timestamp"].isna().any():
            p.append(f"{int(df.timestamp.isna().sum())} touchpoint(s) with no timestamp")
        mixed = df.groupby("applicant_id")["enrolled"].nunique()
        if (mixed > 1).any():
            p.append(f"{int((mixed > 1).sum())} applicant(s) have enrolled = 0 on some rows and 1 on others")
        df["channel"] = df["channel"].astype(str).str.strip().str.lower()
        if df["channel"].nunique() < 2:
            p.append("need at least 2 different channels to compare")
        if df["enrolled"].sum() == 0:
            p.append("no enrolled applicants, so there is nothing to attribute")
        unknown = sorted(set(df["channel"]) - KNOWN_CHANNELS)
        if unknown:
            warn(f"note: channel name(s) not in the template list, kept as is: {', '.join(unknown)}")
    if p:
        raise InputError("touchpoints file", p)
    return df


def holdout(src, metric="enrollments_per_100_cs"):
    df, p = _read(src), []
    _common(df, ["unitid", "arm", metric], "unitid", p, unique_id=True)
    if not p:
        df["arm"] = df["arm"].astype(str).str.strip().str.lower()
        bad = ~df["arm"].isin(["treat", "holdout"])
        if bad.any():
            p.append(f"arm must be 'treat' or 'holdout' ({int(bad.sum())} other value(s))")
        v = pd.to_numeric(df[metric], errors="coerce")
        if v.isna().any() or (v < 0).any():
            p.append(f"{metric} must be a number 0 or more on every row")
        df[metric] = v
        for arm in ("treat", "holdout"):
            if (df["arm"] == arm).sum() < 5:
                p.append(f"fewer than 5 schools in the '{arm}' arm; the readout would not mean much")
    if p:
        raise InputError("holdout file", p)
    return df


# ---------------------------------------------------------------- inputs for the extended modules
def _need_rows(df, n, what, p):
    if 0 < len(df) < n:
        p.append(f"only {len(df)} rows; {what} needs at least {n}")


def choice_responses(src, design):
    """Conjoint answers: respondent_id, version, task, choice (1 = course A, 2 = course B, 0 = neither).
    Optional 0/1 group columns: cc, first_gen."""
    df, p = _read(src), []
    _common(df, ["respondent_id", "version", "task", "choice"], "respondent_id", p)
    if not p:
        for c in ("version", "task", "choice"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        if df[["version", "task", "choice"]].isna().any().any():
            p.append("version, task and choice must be numbers")
        elif not df.choice.isin([0, 1, 2]).all():
            p.append("choice must be 1 (course A), 2 (course B) or 0 (neither)")
        else:
            df[["version", "task", "choice"]] = df[["version", "task", "choice"]].astype(int)
            known = set(zip(design.version, design.task))
            unknown = [(v, t) for v, t in zip(df.version, df.task) if (v, t) not in known]
            if unknown:
                p.append(f"{len(unknown)} answer(s) to a question not in the design, e.g. version {unknown[0][0]} question {unknown[0][1]}")
            multi = df.groupby("respondent_id").version.nunique()
            if (multi > 1).any():
                p.append(f"{int((multi > 1).sum())} respondent(s) answered more than one version")
            if df.duplicated(["respondent_id", "task"]).any():
                p.append("a respondent answered the same question twice")
        for c in ("cc", "first_gen"):
            _binary(df, c, p, required=False)
    if p:
        raise InputError("choice responses", p)
    seg = df.groupby("respondent_id")[["cc", "first_gen"]].max().astype(bool).reset_index()
    return df, seg


def uplift_pilot(src):
    """Randomized reminder pilot: applicant_id, arm (none/general/targeted), finished (0/1), plus any
    numeric feature columns known before the reminder (days stuck, stage flags, opens...)."""
    df, p = _read(src), []
    _common(df, ["applicant_id", "arm", "finished"], "applicant_id", p, unique_id=True)
    feats = []
    if not p:
        df["arm"] = df.arm.astype(str).str.strip().str.lower()
        bad = ~df.arm.isin(["none", "general", "targeted"])
        if bad.any():
            p.append(f"arm must be none, general or targeted ({int(bad.sum())} other value(s))")
        _binary(df, "finished", p)
        for c in df.columns:
            if c in ("applicant_id", "arm", "finished"):
                continue
            v = pd.to_numeric(df[c], errors="coerce")
            if v.notna().all():
                df[c] = v; feats.append(c)
        if not feats:
            p.append("no numeric feature columns found (e.g. days_stuck, stuck_github)")
        for a in ("none", "general", "targeted"):
            if (df.arm == a).sum() < 30:
                p.append(f"fewer than 30 applicants in arm '{a}'")
    if p:
        raise InputError("uplift pilot", p)
    return df, feats


def weekly_outreach(src, channels):
    """Weekly panel: week (YYYY-MM-DD, week start), region, applications, and one column per channel."""
    df, p = _read(src), []
    _common(df, ["week", "region", "applications", *channels], "region", p)
    if not p:
        wk = pd.to_datetime(df.week, errors="coerce", format="mixed")
        if wk.isna().any():
            p.append(f"{int(wk.isna().sum())} unreadable week date(s); use YYYY-MM-DD")
        _counts(df, ["applications"], p)
        for c in channels:
            v = pd.to_numeric(df[c], errors="coerce")
            if v.isna().any() or (v < 0).any():
                p.append(f"{c} must be a number 0 or more on every row")
            df[c] = v
        if not p:
            df["week"] = ((wk - wk.min()).dt.days // 7).astype(int)
            if df.duplicated(["week", "region"]).any():
                p.append("more than one row for the same week and region")
            if df.week.nunique() < 26:
                p.append(f"only {df.week.nunique()} weeks; the mix model needs 26 or more")
            if df.region.nunique() < 4:
                p.append(f"only {df.region.nunique()} regions; need 4 or more")
            full = df.week.nunique() * df.region.nunique()
            if len(df) != full:
                p.append(f"{full - len(df)} missing region-week rows (every region needs every week)")
    if p:
        raise InputError("weekly outreach", p)
    return df


def website_logs(src, arms, sources, devices, phases):
    """Logged visits from bandit_server.py: source, device, phase, arm, propensity, applied."""
    df, p = _read(src), []
    _common(df, ["source", "device", "phase", "arm", "propensity", "applied"], "arm", p)
    if not p:
        for c, ok in (("source", sources), ("device", devices), ("phase", phases), ("arm", arms)):
            bad = ~df[c].isin(ok)
            if bad.any():
                p.append(f"{c} has {int(bad.sum())} unknown value(s), e.g. '{df.loc[bad, c].iloc[0]}'")
        pr = pd.to_numeric(df.propensity, errors="coerce")
        if pr.isna().any() or (pr <= 0).any() or (pr > 1).any():
            p.append("propensity must be between 0 and 1 (the logged probability of the message shown)")
        df["propensity"] = pr
        _binary(df, "applied", p)
    if p:
        raise InputError("website logs", p)
    return df


def course_activity(src):
    """One row per student per week while enrolled: student_id, week, missed_assignment, missed_session,
    office_hours, dropped_next (1 if the student stopped after this week). Optional 0/1: cc, first_gen,
    works_20plus, prior_coding."""
    df, p = _read(src), []
    _common(df, ["student_id", "week", "missed_assignment", "missed_session", "office_hours", "dropped_next"], "student_id", p)
    if not p:
        _counts(df, ["week"], p)
        for c in ("missed_assignment", "missed_session", "office_hours", "dropped_next"):
            _binary(df, c, p)
        for c in ("cc", "first_gen", "works_20plus", "prior_coding"):
            _binary(df, c, p, required=False)
        if not p:
            df["week"] = df.week.astype(int)
            if df.duplicated(["student_id", "week"]).any():
                p.append("more than one row for the same student and week")
            after = df.sort_values("week").groupby("student_id").dropped_next.apply(lambda s: s.iloc[:-1].sum())
            if (after > 0).any():
                p.append(f"{int((after > 0).sum())} student(s) have rows after the week they stopped")
            df = df.sort_values(["student_id", "week"])
            df["missed_streak"] = (df.groupby("student_id").missed_assignment
                                   .transform(lambda s: s.rolling(2, min_periods=2).sum().fillna(0) >= 2).astype(int))
    if p:
        raise InputError("course activity", p)
    return df.reset_index(drop=True)


def outcomes(src, covariates):
    """student_id, codepath (0/1), internship (0/1), the covariates, optional employed_in_tech (0/1) and
    first_year_salary (blank if not employed)."""
    df, p = _read(src), []
    _common(df, ["student_id", "codepath", "internship", *covariates], "student_id", p, unique_id=True)
    if not p:
        _binary(df, "codepath", p); _binary(df, "internship", p)
        for c in covariates:
            v = pd.to_numeric(df[c], errors="coerce")
            if v.isna().any():
                p.append(f"{c} must be a number on every row")
            df[c] = v
        df["first_year_salary"] = pd.to_numeric(df.get("first_year_salary"), errors="coerce") if "first_year_salary" in df else float("nan")
        s = df.first_year_salary.dropna()
        if len(s) and ((s < 10000) | (s > 500000)).any():
            p.append("first_year_salary has values outside $10,000-$500,000; check units")
        for g in (0, 1):
            if (df.codepath == g).sum() < 50:
                p.append(f"fewer than 50 students with codepath={g}")
    if p:
        raise InputError("outcomes", p)
    return df


def demand_history(src):
    """term (YYYY-Spring / YYYY-Summer / YYYY-Fall), course, region, applications, partner_schools; optional enrollments."""
    df, p = _read(src), []
    _common(df, ["term", "course", "region", "applications", "partner_schools"], "course", p)
    if not p:
        ok = df.term.astype(str).str.match(r"^\d{4}-(Spring|Summer|Fall)$")
        if not ok.all():
            p.append(f"term must look like 2026-Fall ({int((~ok).sum())} other value(s))")
        _counts(df, ["applications", "partner_schools"] + (["enrollments"] if "enrollments" in df else []), p)
        if not p:
            if df.duplicated(["term", "course", "region"]).any():
                p.append("more than one row for the same term, course and region")
            if df.term.nunique() < 6:
                p.append(f"only {df.term.nunique()} terms of history; need 6 or more")
            if "enrollments" in df and (df.enrollments > df.applications).any():
                p.append("enrollments larger than applications on some rows")
    if p:
        raise InputError("demand history", p)
    return df


def clip_performance(src):
    """clip_id, doubt_id, week, views, signups (from the clip's UTM link)."""
    df, p = _read(src), []
    _common(df, ["clip_id", "doubt_id", "week", "views", "signups"], "clip_id", p)
    if not p:
        _counts(df, ["week", "views", "signups"], p)
        if not p and (df.signups > df.views).any():
            p.append("signups larger than views on some rows")
    if p:
        raise InputError("clip performance", p)
    return df


LOADERS = {"applicants": applicants, "sent": sent, "test_results": test_results,
           "touchpoints": touchpoints, "holdout": holdout,
           "uplift_pilot": lambda f: uplift_pilot(f)[0],
           "weekly_outreach": lambda f: weekly_outreach(f, ["info_sessions", "tech_fellow_hours", "social_spend",
                                                            "creator_posts", "email_sends_k"]),
           "course_activity": course_activity, "demand_history": demand_history, "clip_performance": clip_performance,
           "outcomes": lambda f: outcomes(f, ["cc", "first_gen", "gpa_band", "year", "prior_internship",
                                              "prior_coding", "msi_school"])}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in LOADERS:
        sys.exit(f"usage: python3 validate.py [{'|'.join(LOADERS)}] file.csv")
    try:
        d = LOADERS[sys.argv[1]](sys.argv[2])
        print(f"OK: {len(d):,} rows, all checks passed")
    except InputError as e:
        sys.exit(str(e))
