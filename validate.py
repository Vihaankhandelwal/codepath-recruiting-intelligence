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


LOADERS = {"applicants": applicants, "sent": sent, "test_results": test_results,
           "touchpoints": touchpoints, "holdout": holdout}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in LOADERS:
        sys.exit(f"usage: python3 validate.py [{'|'.join(LOADERS)}] file.csv")
    try:
        d = LOADERS[sys.argv[1]](sys.argv[2])
        print(f"OK: {len(d):,} rows, all checks passed")
    except InputError as e:
        sys.exit(str(e))
