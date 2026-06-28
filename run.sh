#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────
# Quick launcher for Deepfake Detector Pro v2 — Web Edition.
# Creates a venv (first run), installs deps, then runs app.py.
# ──────────────────────────────────────────────────────────────
set -e

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "→ Creating virtual environment (.venv) ..."
    python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "→ Installing dependencies ..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo "→ Starting Flask ..."
exec python app.py