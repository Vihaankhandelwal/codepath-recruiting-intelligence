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
