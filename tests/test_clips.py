import subprocess, sys
import pandas as pd
import doubts_and_clips as dc


def test_vtt_parser_drops_rolling_duplicates(tmp_path):
    f = tmp_path / "x.en.vtt"
    f.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nhello <c>there</c>\n\n"
                 "00:00:03.000 --> 00:00:05.000\nhello there\nnew line\n")
    assert dc.parse_vtt(f) == [(1, "hello there"), (3, "new line")]


def test_finds_the_right_window_for_every_doubt(root, tmp_path):
    subprocess.run([sys.executable, str(root / "doubts_and_clips.py"), "--vtt", str(root / "tests/fixtures"),
                    "--out", str(tmp_path)], capture_output=True, text=True, check=True)
    c = pd.read_csv(tmp_path / "clip_candidates.csv")
    top = c[c["rank"] == 1].set_index("doubt_id")
    assert len(top) == len(dc.DOUBTS) and (top.status == "ready to review").all()
    assert "hours a week" in top.loc["time", "excerpt"]


def test_empty_caption_folder_gives_clear_message(root, tmp_path):
    r = subprocess.run([sys.executable, str(root / "doubts_and_clips.py"), "--vtt", str(tmp_path), "--out", str(tmp_path)],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "No caption windows" in r.stderr


def test_excluded_videos_are_skipped(root, tmp_path):
    src = root / "tests/fixtures/demo.en.vtt"
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "demo.en.vtt").write_text(src.read_text())
    (tmp_path / "v" / "v5rVW3VnVEM.en.vtt").write_text(src.read_text())
    r = subprocess.run([sys.executable, str(root / "doubts_and_clips.py"), "--vtt", str(tmp_path / "v"), "--out", str(tmp_path)],
                       capture_output=True, text=True, check=True)
    assert "skipping v5rVW3VnVEM" in r.stdout
    assert not pd.read_csv(tmp_path / "clip_candidates.csv").video.str.contains("Claude Corps").any()


def test_review_file_covers_every_doubt(root):
    rev = pd.read_csv(root / "data/clip_review.csv")
    assert set(rev.doubt_id) == {d[0] for d in dc.DOUBTS}
    assert rev.verdict.isin(["good", "partial", "miss"]).all()
