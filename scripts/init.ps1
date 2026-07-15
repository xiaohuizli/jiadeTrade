$ErrorActionPreference = "Stop"

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e . pytest
.\.venv\Scripts\python.exe -m compileall -q cli tradingagents
.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q
