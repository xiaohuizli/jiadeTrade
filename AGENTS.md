# TradingAgents Agent Guide

## Startup Workflow

1. Read `README.md`, `feature_list.json`, and the latest entry in `progress.md`.
2. Install dependencies with `./init.sh` on macOS/Linux or `./scripts/init.ps1` on Windows when the virtual environment is missing.
3. Follow the one-feature-at-a-time rule: select one active feature or fix and record its status before making broad changes.

## Default Scope

- Treat the Codex CLI path as China A-share only.
- Preserve the existing `codex --ticker ...` command while supporting simplified query input.
- Default simplified stock analysis to Codex multi-agent mode.
- Do not invent prices, indicators, announcements, financial statement values, or news headlines; use source-backed context.

## Simplified Query Entry

Use the simplified query flow when the user enters a six-digit China A-share ticker or a query phrase such as `查询000997`.

Supported examples:

```powershell
.\.venv\Scripts\python.exe -m cli.main query 000997
.\.venv\Scripts\python.exe -m cli.main query 查询000997
.\.venv\Scripts\python.exe -m cli.main 000997
.\.venv\Scripts\python.exe -m cli.main 查询000997
.\.venv\Scripts\python.exe -m cli.main 查询 000997
```

The flow resolves `600xxx`/`688xxx` to `.SS` and `000xxx`/`001xxx`/`002xxx`/`003xxx`/`300xxx`/`301xxx` to `.SZ`.

## Implementation Rules

- Write focused tests before behavior changes.
- Keep the non-interactive CLI path in `cli/main.py`.
- Keep A-share-specific source adapters in `tradingagents/dataflows/china_a_share.py`.
- Keep Codex prompt source context in `tradingagents/codex/data_context.py`.
- Run focused tests before claiming a CLI behavior works.
- Update `feature_list.json` and append verification evidence to `progress.md` when behavior or release status changes.

## Definition of Done

- The requested behavior and its focused tests pass.
- The required verification command below passes.
- User-facing behavior and configuration changes are documented.
- Generated data, secrets, reports, caches, and local Codex state are not committed.
- `progress.md` records the files changed, verification result, blockers, and next step.

## End of Session

1. Keep the repository restartable: run verification and leave no generated files staged.
2. Update feature status and append verification evidence to `progress.md`.
3. Refresh `session-handoff.md` with blockers, changed files, and recommended next steps when work remains.

## Verification

Run at least:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q
```

For broader confidence, run:

```powershell
.\.venv\Scripts\python.exe -m pytest -m unit -q
```
