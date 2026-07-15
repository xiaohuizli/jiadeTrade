# Progress

## 2026-07-15 — Public installation instructions

- Last Updated: 2026-07-15
- Current Objective: make setup steps copyable for GitHub users.
- Status: complete
- Files: `README.md`, `progress.md`.
- Verification Evidence: `git diff --check` passed; clone URL, Windows/macOS/Linux setup, Codex login, model override, and first query are documented.
- Blockers: none.
- Recommended Next Step: keep installation commands synchronized with future CLI or model changes.

## 2026-07-15 — GitHub release preparation

- Last Updated: 2026-07-15
- Current Objective: create a clean, verified initial Git repository for GitHub distribution.
- Status: complete
- Scope: package the current China A-share Codex implementation as a clean repository snapshot.
- Files: README, AGENTS.md, repository Skill, contribution guide, bootstrap scripts, ignore rules, and release state.
- Verification Evidence:
  - `.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q` — 48 passed.
  - `.\.venv\Scripts\python.exe -m pytest -m unit -q` — 122 passed.
- Release Evidence: old Git metadata removed; a new `main` repository was initialized with 62 publish candidates and no candidate file over 1 MiB.
- Blockers: GitHub remote URL is not configured.
- Recommended Next Step: create the GitHub repository, configure `origin`, and push `main`.
