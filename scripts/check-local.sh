#!/bin/sh
# Runs the same checks as CI. Use it before asking for review.
set -e
cd "$(dirname "$0")/.."
PY=".venv/bin/python"
[ -x "$PY" ] || PY=".venv/Scripts/python.exe"
[ -x "$PY" ] || { echo "Create the virtual environment first, see docs/setup.md"; exit 1; }
"$PY" scripts/check_docs_pairs.py
"$PY" -m unittest discover -s tests
