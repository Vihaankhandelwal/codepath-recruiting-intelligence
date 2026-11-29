"""
Serves the adaptive website engine. No personal data in, none stored.

  GET  /variant?source=tiktok&device=mobile&phase=open
       -> {"arm": "free_5hrs", "message": "...", "propensity": 0.71, "holdout": false, "log_id": "..."}
  POST /event   {"log_id": "...", "applied": 1}     (called when the visitor starts an application)
  GET  /health

Every request is logged (context, arm, propensity, outcome) to a CSV that the nightly refit reads:
  python3 website_bandit.py --refit logs/website_events.csv --model data/website/model.json
Anything unexpected (bad input, missing model) returns the safe default message.

Run:  python3 bandit_server.py --model data/website/model.json --port 8787 --log logs/website_events.csv
"""
import argparse
import csv
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

import website_bandit as wb


class Engine:
    def __init__(self, model_path, log_path, explore=0.10, seed=None):
        self.rng = np.random.default_rng(seed)
        self.explore = explore
        self.lock = threading.Lock()
        self.log_path = Path(log_path); self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.pending = {}
        try:
            self.model = wb.BayesLogit.from_json(json.loads(Path(model_path).read_text()))
        except Exception:
            self.model = None
        self.table = self.model.policy_table(self.rng, explore) if self.model else None
        if not self.log_path.exists():
            with self.log_path.open("w", newline="") as f:
                csv.writer(f).writerow(["log_id", "source", "device", "phase", "arm", "propensity", "holdout", "applied"])

    def variant(self, source, device, phase):
        ok = source in wb.SOURCES and device in wb.DEVICES and phase in wb.PHASES and self.table is not None
        log_id = uuid.uuid4().hex
        if not ok:
            return {"arm": wb.DEFAULT_ARM, "message": wb.MESSAGES[wb.DEFAULT_ARM], "propensity": None,
                    "holdout": False, "log_id": None, "default": True}
        pr = self.table[(source, device, phase)]
        with self.lock:
            hold = self.rng.random() < self.explore
            if hold:
                i = int(self.rng.integers(len(wb.ARMS)))
            else:
                ts = (pr - self.explore / len(wb.ARMS)) / (1 - self.explore)
                i = int(self.rng.choice(len(wb.ARMS), p=ts / ts.sum()))
            arm = wb.ARMS[i]
            self.pending[log_id] = [log_id, source, device, phase, arm, round(float(pr[i]), 5), int(hold), 0]
        return {"arm": arm, "message": wb.MESSAGES[arm], "propensity": float(pr[i]), "holdout": bool(hold),
                "log_id": log_id, "default": False}

    def event(self, log_id, applied):
        with self.lock:
            row = self.pending.pop(log_id, None)
            if row is None:
                return False
            row[-1] = int(bool(applied))
            with self.log_path.open("a", newline="") as f:
                csv.writer(f).writerow(row)
        return True

    def flush(self):
        """Write visits that never applied (call periodically, e.g. after 30 minutes)."""
        with self.lock:
            rows, self.pending = list(self.pending.values()), {}
            with self.log_path.open("a", newline="") as f:
                csv.writer(f).writerows(rows)
        return len(rows)


def make_handler(engine):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/health":
                return self._send(200, {"ok": True, "model_loaded": engine.model is not None})
            if u.path == "/variant":
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                return self._send(200, engine.variant(q.get("source", ""), q.get("device", ""), q.get("phase", "")))
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if urlparse(self.path).path != "/event":
                return self._send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(n) or b"{}")
                ok = engine.event(str(d.get("log_id", "")), d.get("applied", 0))
            except Exception:
                ok = False
            self._send(200 if ok else 400, {"ok": ok})

        def log_message(self, *a):
            pass
    return H


def serve(model, log, port=8787, explore=0.10):
    eng = Engine(model, log, explore)
    srv = ThreadingHTTPServer(("0.0.0.0", port), make_handler(eng))
    return srv, eng


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="data/website/model.json")
    ap.add_argument("--log", default="logs/website_events.csv")
    ap.add_argument("--port", type=int, default=8787)
    a = ap.parse_args()
    srv, _ = serve(a.model, a.log, a.port)
    print(f"serving on :{a.port}")
    srv.serve_forever()
