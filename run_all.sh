#!/usr/bin/env bash
# Rebuilds every output and runs the full test suite. Stops at the first failure.
#   ./run_all.sh                         (uses raw/Most-Recent-Cohorts-Institution.csv if present)
#   SCORECARD=/path/to/file.csv ./run_all.sh
set -euo pipefail
cd "$(dirname "$0")"
SC="${SCORECARD:-raw/Most-Recent-Cohorts-Institution.csv}"

echo "== 1. Campus engine"
if [ -f "$SC" ]; then python3 campus_engine.py --scorecard "$SC" --out data/
else echo "(no Scorecard file at $SC; running on demo data)"; python3 campus_engine.py --demo --out data/demo/; fi

echo "== 2. Skills radar (cached feeds)"
if [ -d raw/jobs ]; then python3 skills_radar.py --cache raw/jobs --out data/ --offline; else echo "(no raw/jobs cache; skipped, keeps last run)"; fi

echo "== 3. Clip finder"
# Set EMBED_MODEL=/path/to/all-MiniLM-L6-v2-onnx for the hybrid scoring used in our results (TF-IDF alone picks differ).
if [ -d raw/clips ]; then python3 doubts_and_clips.py --vtt raw/clips --out data/ ${EMBED_MODEL:+--embed-model "$EMBED_MODEL"}
else echo "(no raw/clips captions; skipped, keeps last run)"; fi

echo "== 3b. Blind test on later-found partners"
if [ -f "$SC" ]; then python3 blind_test.py --scorecard "$SC"; fi

echo "== 4. Phase 3 and 4 (demo data + real holdout plan)"
python3 phase3_nudges.py --demo --out data/phase3/
python3 phase4_attribution.py --demo --out data/phase4/
python3 phase4_attribution.py --plan-holdout data/top_targets.csv --n-schools 100 --out data/phase4/

echo "== 5. Tests"
SCORECARD="$SC" python3 -m pytest -q tests/ --junitxml=tests/results.xml
python3 export_dashboard.py
