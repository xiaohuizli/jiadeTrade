# Contributing

## Setup

Windows PowerShell:

```powershell
.\scripts\init.ps1
```

macOS/Linux:

```bash
./init.sh
```

## Workflow

1. Read `AGENTS.md`, `feature_list.json`, and the latest `progress.md` entry.
2. Work on one feature or fix at a time.
3. Add or update a focused test before changing behavior.
4. Run focused tests, then the required repository verification.
5. Update documentation and record verification evidence in `progress.md`.

Required verification:

```powershell
.\.venv\Scripts\python.exe -m compileall -q cli tradingagents
.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q
```

Broader unit verification:

```powershell
.\.venv\Scripts\python.exe -m pytest -m unit -q
```

Do not commit `.env`, login credentials, generated reports, market-data caches,
temporary PDFs/CSVs, virtual environments, or local Codex run directories.
