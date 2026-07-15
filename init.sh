#!/usr/bin/env sh
set -eu

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e . pytest
.venv/bin/python -m compileall -q cli tradingagents
.venv/bin/python -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q
