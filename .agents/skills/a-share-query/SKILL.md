---
name: a-share-query
description: Use when the user enters a China A-share ticker, 查询 followed by a ticker, or asks to start a TradingAgents Codex multi-agent stock report from shorthand input.
---

# A-share Query

## Purpose

Start the TradingAgents Codex multi-agent report from concise China A-share input.

## Accepted Inputs

- `000997`
- `查询000997`
- `查询 000997`
- `600519.SS`
- `查询：000997.SZ`

Reject non-A-share symbols such as `AAPL`, `0700.HK`, and crypto tickers.

## Command Mapping

Prefer the simplified CLI:

```powershell
.\.venv\Scripts\python.exe -m cli.main query 000997
```

On macOS/Linux, use `.venv/bin/python` instead. Bare input is also supported:

```powershell
.\.venv\Scripts\python.exe -m cli.main 000997
.\.venv\Scripts\python.exe -m cli.main 查询000997
.\.venv\Scripts\python.exe -m cli.main 查询 000997
```

The simplified command uses:

- `--date`: defaults to today
- `--analysts`: defaults to `market,news,fundamentals`
- `--output-language`: defaults to `Chinese`
- multi-agent mode by default

## Expected Flow

1. Parse the shorthand input into a ticker.
2. Resolve the ticker to `.SS` or `.SZ`.
3. Build source-backed China A-share data context.
4. Run Codex multi-agent analysis.
5. Print the final Markdown report to the Codex chat output.

## Verification

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py -q
```
