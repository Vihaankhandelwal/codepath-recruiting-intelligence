import json
import pandas as pd
import skills_radar as sr


def test_skill_tagger_avoids_known_false_positives():
    assert "Java" not in sr.tag("We use JavaScript and TypeScript")
    assert "Security fundamentals" not in sr.tag("Benefits include social security matching")
    assert "LLMs / generative AI" not in sr.tag("We are an AI company")
    assert {"Python", "SQL", "LLMs / generative AI"} <= set(sr.tag("Python, Postgres and building RAG with LLMs"))


def test_role_families():
    assert sr.role_family("Security Engineer Intern") == "Security"
    assert sr.role_family("Machine Learning Intern") == "AI / ML / Data science"
    assert sr.role_family("iOS Engineer, New Grad") == "Mobile"
    assert sr.role_family("Software Engineer Intern") == "Software engineering (general)"


def test_offline_run_from_cached_feeds(root, tmp_path, monkeypatch):
    cache = tmp_path / "jobs"; cache.mkdir()
    jobs = [{"title": "Software Engineer Intern", "content": "&lt;p&gt;Python, SQL, Git, data structures&lt;/p&gt;",
             "location": {"name": "SF"}, "absolute_url": "u1", "updated_at": "2026-11-01"},
            {"title": "Security Engineer, New Grad", "content": "incident response, network security, Linux",
             "location": {"name": "NYC"}, "absolute_url": "u2", "updated_at": "2026-11-01"},
            {"title": "Senior Staff Engineer", "content": "Python", "location": {"name": "SF"}, "absolute_url": "u3"}]
    monkeypatch.setattr(sr, "GREENHOUSE", ["acme"]); monkeypatch.setattr(sr, "LEVER", [])
    (cache / "gh_acme.json").write_text(json.dumps({"jobs": jobs}))
    monkeypatch.setattr("sys.argv", ["skills_radar.py", "--cache", str(cache), "--out", str(tmp_path), "--offline"])
    sr.main()
    posts = pd.read_csv(tmp_path / "skills_postings.csv")
    assert len(posts) == 2                                      # senior role filtered out
    cov = pd.read_csv(tmp_path / "skills_coverage.csv")
    assert cov.loc[(cov.role == "Security") & (cov.pathway == "Cybersecurity"), "coverage"].item() > 0
