"""Shared Markdown formatting helpers for Codex reports."""

from __future__ import annotations

SOURCE_ATTRIBUTION = (
    "Yahoo Finance/TradingAgents dataflows (historical OHLCV, indicators, "
    "and financial statements when available); Eastmoney (realtime quote and "
    "fund flow); CNINFO (official announcements); configured news/fundamental "
    "vendors when available."
)


def format_conclusion_preface(
    *,
    resolved_ticker: str,
    analysis_date: str,
    decision: str,
    core_judgment: str | None = None,
) -> str:
    """Return the conclusion-first preface placed before full reports."""
    judgment = (core_judgment or "").strip()
    if not judgment:
        judgment = "See the final summary in the full report below."

    return "\n".join(
        [
            "## 结论",
            "",
            f"- 标的：{resolved_ticker}",
            f"- 日期：{analysis_date}",
            f"- 评级：{decision}",
            f"- 核心判断：{judgment}",
            f"- 数据来源：{SOURCE_ATTRIBUTION}",
            "",
            "---",
            "",
            "## 完整报告",
        ]
    )


__all__ = ["SOURCE_ATTRIBUTION", "format_conclusion_preface"]
