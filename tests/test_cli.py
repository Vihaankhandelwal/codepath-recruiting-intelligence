"""Every script runs end to end from the command line, and bad input stops it cleanly."""
import subprocess, sys
import pandas as pd


def run(root, *args):
    return subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True, timeout=600)


def test_campus_demo(root, tmp_path):
    r = run(root, "campus_engine.py", "--demo", "--out", str(tmp_path))
    assert r.returncode == 0, r.stderr
    for f in ["demo_top_targets.csv", "demo_hubspot_import.csv", "demo_metro_clusters.csv", "demo_campus_metrics.csv"]:
        assert (tmp_path / f).exists()


def test_phase3_demo_and_real_paths(root, tmp_path):
    assert run(root, "phase3_nudges.py", "--demo", "--out", str(tmp_path)).returncode == 0
    r = run(root, "phase3_nudges.py", "--applicants", "templates/applicants_template.csv", "--sent",
            "templates/reminders_sent_template.csv", "--today", "2026-10-12", "--deadline", "2026-10-30", "--out", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert pd.read_csv(tmp_path / "funnel.csv").applicants.iloc[0] == 2
    r = run(root, "phase3_nudges.py", "--analyze", "templates/test_results_template.csv")
    assert "ship variant" in r.stdout


def test_phase4_demo_and_real_paths(root, tmp_path):
    assert run(root, "phase4_attribution.py", "--demo", "--out", str(tmp_path)).returncode == 0
    assert run(root, "phase4_attribution.py", "--touchpoints", "templates/touchpoints_template.csv", "--out", str(tmp_path)).returncode == 0
    r = run(root, "phase4_attribution.py", "--holdout", "templates/holdout_template.csv", "--out", str(tmp_path))
    assert r.returncode == 0 and (tmp_path / "holdout_readout.csv").exists()


def test_bad_file_stops_with_a_readable_message(root, tmp_path):
    bad = tmp_path / "bad.csv"
    pd.DataFrame({"applicant_id": ["a"], "email": ["a@b.edu"], "started_at": ["2026-10-01"]}).to_csv(bad, index=False)
    r = run(root, "phase3_nudges.py", "--applicants", str(bad), "--today", "2026-10-12", "--deadline", "2026-10-30",
            "--out", str(tmp_path / "o"))
    assert r.returncode != 0 and "Input check failed" in r.stderr and "personal-data" in r.stderr
    assert not (tmp_path / "o" / "funnel.csv").exists()
    r = run(root, "validate.py", "applicants", str(bad))
    assert r.returncode != 0


def test_missing_arguments_explain_themselves(root):
    r = run(root, "phase3_nudges.py", "--applicants", "templates/applicants_template.csv")
    assert r.returncode != 0 and "--today" in r.stderr
