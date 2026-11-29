"""
Clip cutter: turns each approved clip into a 9:16 vertical video with burned-in captions and a
tracked link, ready for the social team's review queue.

For every doubt marked usable in data/clip_review.csv it takes the clip finder's chosen window
(data/clip_candidates.csv, rank 1), then:
  1. Captions: the YouTube caption cues inside the window, shifted to start at 0 (.srt), burned in
     large, high on the lower third (where Reels/TikTok UI doesn't cover them).
  2. Framing: finds where the motion is (the person talking) by frame differencing on a low-res
     copy, in 5-second segments, and moves a 9:16 crop to follow it, only when the speaker moves
     clearly (hysteresis), so the frame doesn't jitter.
  3. Encodes 1080x1920 H.264 (veryfast) + AAC.
  4. Writes a manifest with a UTM-tagged apply link per clip, so sign-ups can be traced back to the
     clip and doubt (clip_bandit.py reads those numbers).

Source videos: CodePath supplies the MP4s of its own videos (named <video_id>.mp4). Nothing is
downloaded here, and nothing posts automatically: a person approves every clip.

Usage
  python3 cut_clips.py --videos path/to/mp4s --vtt raw/clips --out clips_out/
  python3 cut_clips.py --selftest      # builds a synthetic video and cuts it
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

OUT_W, OUT_H = 1080, 1920
APPLY = "https://www.codepath.org/?utm_source={src}&utm_medium=short_clip&utm_campaign=doubt_{doubt}&utm_content={clip}"


def ts(s):
    p = [float(x) for x in s.replace(",", ".").split(":")]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def srt_time(t):
    t = max(t, 0)
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"


def vtt_cues(path):
    cues, cur = [], None
    for line in Path(path).read_text(errors="ignore").splitlines():
        m = re.match(r"([\d:.]+)\s+-->\s+([\d:.]+)", line)
        if m:
            cur = [ts(m.group(1)), ts(m.group(2)), []]
            cues.append(cur)
        elif cur is not None and line.strip():
            cur[2].append(re.sub(r"<[^>]+>", "", line).strip())
    out, last = [], ""
    for a, b, txt in cues:  # YouTube auto-captions repeat the previous line; keep only new text
        t = " ".join(x for x in txt if x and x != last).strip()
        if txt:
            last = txt[-1]
        if t:
            out.append((a, b, t))
    return out


def window_srt(cues, start, dur, words_per_card=7):
    """Captions for [start, start+dur), re-timed from 0, split into short cards."""
    cards = []
    for a, b, t in cues:
        if b <= start or a >= start + dur:
            continue
        w = t.split()
        n = max(1, int(np.ceil(len(w) / words_per_card)))
        step = (b - a) / n
        for i in range(n):
            cards.append((max(a + i * step - start, 0), min(a + (i + 1) * step - start, dur),
                          " ".join(w[i * words_per_card:(i + 1) * words_per_card])))
    return "\n".join(f"{i + 1}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n" for i, (a, b, t) in enumerate(cards))


def probe(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-show_entries", "format=duration", "-of", "csv=p=0:s=,", str(video)],
                       capture_output=True, text=True, check=True).stdout.split()
    w, h = [int(x) for x in r[0].split(",")[:2]]
    return w, h, float(r[-1].split(",")[-1])


def motion_centers(video, start, dur, seg=5.0, lw=160):
    """Horizontal center of motion per segment, as a fraction of frame width."""
    w, h, _ = probe(video)
    lh = int(round(lw * h / w / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", str(video),
                          "-vf", f"fps=4,scale={lw}:{lh},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, lh, lw).astype(float)
    if len(F) < 2:
        return [0.5]
    diff = np.abs(np.diff(F, axis=0)).sum(1)  # frames x columns
    per = int(seg * 4)
    centers = []
    for i in range(0, len(diff), per):
        e = diff[i:i + per].sum(0)
        e = np.convolve(e, np.ones(lw // 8) / (lw // 8), mode="same")
        if e.max() <= 0:
            centers.append(0.5); continue
        k = e >= 0.5 * e.max()                      # the region with most motion, then its centroid
        centers.append(float((np.arange(lw)[k] * e[k]).sum() / e[k].sum() / lw))
    return centers


def crop_expr(centers, src_w, src_h, seg=5.0, hysteresis=0.12):
    cw = int(src_h * 9 / 16) // 2 * 2
    cw = min(cw, src_w)
    xs, cur = [], None
    for c in centers:
        if cur is None or abs(c - cur) > hysteresis:
            cur = c
        xs.append(int(np.clip(cur * src_w - cw / 2, 0, src_w - cw)))
    expr = str(xs[-1])
    for i in range(len(xs) - 2, -1, -1):
        expr = f"if(lt(t\\,{(i + 1) * seg:.1f})\\,{xs[i]}\\,{expr})"
    return cw, expr, xs


def cut(video, start, dur, srt_text, out, workdir):
    w, h, total = probe(video)
    dur = min(dur, max(total - start, 1))
    centers = motion_centers(video, start, dur)
    cw, xexpr, xs = crop_expr(centers, w, h)
    srt = Path(workdir) / (Path(out).stem + ".srt")
    srt.write_text(srt_text)
    style = "FontName=DejaVu Sans,FontSize=13,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000," \
            "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=70"
    sub = str(srt).replace("\\", "/").replace(":", "\\:")
    vf = f"crop={cw}:{h}:{xexpr}:0,scale={OUT_W}:{OUT_H},subtitles='{sub}':force_style='{style}'"
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", str(video), "-vf", vf,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return {"crop_x_by_segment": xs, "duration": dur}


def start_seconds(link):
    m = re.search(r"[?&]t=(\d+)", str(link))
    return int(m.group(1)) if m else 0


def run(videos, vtt_dir, out, review="data/clip_review.csv", candidates="data/clip_candidates.csv", dur=60):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rv = pd.read_csv(review)
    ok = rv[rv.use_clip.str.startswith("yes")]
    cand = pd.read_csv(candidates)
    best = cand[cand["rank"] == 1].set_index("doubt_id")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for r in ok.itertuples():
            b = best.loc[r.doubt_id]
            vid = re.search(r"youtu\.be/([\w-]+)", b.link).group(1)
            st = start_seconds(b.link)
            src = Path(videos) / f"{vid}.mp4"
            clip = f"{r.doubt_id}_{vid}_{st}"
            row = {"clip_id": clip, "doubt_id": r.doubt_id, "video_id": vid, "start_s": st, "verdict": r.verdict,
                   "note": r.note, "apply_link": APPLY.format(src="reels", doubt=r.doubt_id, clip=clip)}
            if not src.exists():
                rows.append({**row, "status": f"waiting for source video {vid}.mp4"}); continue
            cues = vtt_cues(Path(vtt_dir) / f"{vid}.en.vtt")
            info = cut(src, st, dur, window_srt(cues, st, dur), out / f"{clip}.mp4", tmp)
            rows.append({**row, "status": "cut - needs human approval", "file": f"{clip}.mp4", **info})
    man = pd.DataFrame(rows)
    man.to_csv(out / "manifest.csv", index=False)
    return man


def selftest(out):
    """Synthetic 16:9 'talk' video: a bright moving shape (the speaker) on the right third, plus captions."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    src = out / "selftest_src.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x202830:s=1280x720:d=12",
                    "-f", "lavfi", "-i", "sine=frequency=220:duration=12",
                    "-vf", "drawbox=x='900+40*sin(t*3)':y=200:w=180:h=320:color=white@1:t=fill",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(src)], check=True)
    # drawbox x does not animate with t in all builds; add real motion with overlay of a moving box
    src2 = out / "selftest_src2.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-f", "lavfi", "-i", "color=c=white:s=160x300:d=12",
                    "-filter_complex", "[0][1]overlay=x='880+60*sin(t*4)':y=200", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "copy", str(src2)], check=True)
    srt = "1\n00:00:00,500 --> 00:00:04,000\nIt's free for college students\n\n2\n00:00:04,000 --> 00:00:08,000\nabout five hours a week\n"
    with tempfile.TemporaryDirectory() as tmp:
        info = cut(src2, 1, 10, srt, out / "selftest_vertical.mp4", tmp)
    w, h, d = probe(out / "selftest_vertical.mp4")
    return {"width": w, "height": h, "duration": d, **info}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--videos"); ap.add_argument("--vtt", default="raw/clips")
    ap.add_argument("--out", default="clips_out/"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--duration", type=int, default=60)
    a = ap.parse_args()
    if a.selftest:
        print(selftest(a.out)); return
    if not a.videos:
        raise SystemExit("Pass --videos <folder with CodePath's MP4s named <video_id>.mp4>, or --selftest.")
    print(run(a.videos, a.vtt, a.out, dur=a.duration).to_string(index=False))


if __name__ == "__main__":
    main()
