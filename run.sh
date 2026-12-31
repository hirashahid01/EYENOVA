#!/usr/bin/env bash
# EyeNova AI - setup (first run) and start, macOS / Linux
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements-dev.txt
fi
.venv/bin/python -m streamlit run app.py
