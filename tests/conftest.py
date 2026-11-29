import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SCORECARD = ROOT / "raw/Most-Recent-Cohorts-Institution.csv"


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def real_campus():
    """Real College Scorecard run. Skipped when the Scorecard file is not on this machine
    (download link in README)."""
    import os, pandas as pd, campus_engine as ce
    path = Path(os.environ.get("SCORECARD", SCORECARD))
    if not path.exists():
        pytest.skip("College Scorecard file not available; set SCORECARD=/path/to/Most-Recent-Cohorts-Institution.csv")
    raw = pd.read_csv(path, low_memory=False, na_values=["NULL", "PrivacySuppressed"])
    partners = pd.read_csv(ROOT / "data/partners_seed.csv")
    partners = partners[~partners.confidence.astype(str).str.startswith("low")]
    campus = ce.mark_partners(ce.build_campus_table(raw), partners)
    scored, c = ce.pu_fit_scores(campus, boot=10)
    return campus, scored
