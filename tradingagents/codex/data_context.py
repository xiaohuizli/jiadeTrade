"""Source-backed data context for Codex multi-agent prompts."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from tradingagents.dataflows.market_data_validator import (
    DEFAULT_SNAPSHOT_INDICATORS,
    build_verified_market_snapshot,
)
from tradingagents.dataflows.china_a_share import (
    get_cninfo_announcements,
    get_eastmoney_fund_flow,
    get_eastmoney_realtime_quote,
)
from tradingagents.dataflows.stockstats_utils import load_ohlcv
from tradingagents.dataflows.y_finance import (
    get_balance_sheet,
    get_cashflow,
    get_fundamentals,
    get_income_statement,
)
from tradingagents.dataflows.yfinance_news import get_news_yfinance

CONTEXT_SECTION_CHAR_LIMIT = 2_500
NEWS_LOOKBACK_DAYS = 30
ANNOUNCEMENT_LOOKBACK_DAYS = 180
MARKET_LOOKBACK_DAYS = 30
MARKET_INDICATORS = (*DEFAULT_SNAPSHOT_INDICATORS, "vwma", "mfi")
RECENT_OHLCV_ROWS = 10


def _truncate_section(text: str, limit: int = CONTEXT_SECTION_CHAR_LIMIT) -> str:
    stripped = str(text or "").strip()
    if len(stripped) <= limit:
        return stripped
    return stripped[:limit].rstrip() + "\n[truncated]"


def _safe_section(label: str, getter: Callable[[], str]) -> str:
    try:
        content = _truncate_section(getter())
    except Exception as exc:  # noqa: BLE001 - data providers fail independently
        return f"### {label}\n{label} unavailable: {exc}"
    if not content:
        return f"### {label}\n{label} unavailable: empty provider response"
    return f"### {label}\n{content}"


def _date_minus_days(raw_date: str, days: int) -> str:
    parsed = datetime.strptime(raw_date, "%Y-%m-%d").date()
    return (parsed - timedelta(days=days)).isoformat()


def _format_value(value) -> str:
    try:
        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m-%d")
        if isinstance(value, float):
            return f"{value:.2f}"
        return str(value)
    except Exception:  # noqa: BLE001 - formatting is best-effort context building
        return str(value)


def _build_recent_ohlcv_rows(symbol: str, analysis_date: str) -> str:
    data = load_ohlcv(symbol, analysis_date)
    if data is None or data.empty:
        raise ValueError(f"No OHLCV rows available for {symbol}")

    rows = data.copy()
    rows["Date"] = rows["Date"].apply(_format_value)
    recent = rows.tail(RECENT_OHLCV_ROWS)
    lines = [
        f"Recent verified OHLCV rows for {symbol}",
        "",
        "| Date | Open | High | Low | Close | Volume |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, row in recent.iterrows():
        lines.append(
            "| "
            + " | ".join(
                [
                    _format_value(row.get("Date")),
                    _format_value(row.get("Open")),
                    _format_value(row.get("High")),
                    _format_value(row.get("Low")),
                    _format_value(row.get("Close")),
                    _format_value(row.get("Volume")),
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def _build_fund_flow_context(symbol: str) -> str:
    try:
        return get_eastmoney_fund_flow(symbol)
    except Exception as exc:  # noqa: BLE001 - preserve fund context with a quote fallback
        try:
            quote = get_eastmoney_realtime_quote(symbol)
        except Exception as quote_exc:  # noqa: BLE001 - surface both data source failures
            return (
                f"Eastmoney fund flow unavailable: {exc}\n"
                f"Fallback realtime quote unavailable: {quote_exc}\n"
                "MFI/VWMA are included in the Market snapshot section when available."
            )
        return "\n\n".join(
            [
                f"Eastmoney fund flow unavailable: {exc}",
                "Fallback funds context from realtime quote:",
                quote,
                "MFI/VWMA are included in the Market snapshot section when available.",
            ]
        )


def build_codex_data_context(
    *,
    input_ticker: str,
    resolved_ticker: str,
    analysis_date: str,
) -> str:
    """Build a bounded, source-backed context block for Codex child agents."""
    news_start_date = _date_minus_days(analysis_date, NEWS_LOOKBACK_DAYS)
    announcement_start_date = _date_minus_days(analysis_date, ANNOUNCEMENT_LOOKBACK_DAYS)
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sections = [
        "## Source-backed China A-share Data Context",
        "",
        f"- Input ticker: {input_ticker}",
        f"- Resolved ticker: {resolved_ticker}",
        f"- Analysis date: {analysis_date}",
        f"- Context generated at: {generated_at}",
        "- Primary provider: configured TradingAgents dataflows.",
        "",
        _safe_section(
            "Market snapshot",
            lambda: build_verified_market_snapshot(
                resolved_ticker,
                analysis_date,
                look_back_days=MARKET_LOOKBACK_DAYS,
                indicators=MARKET_INDICATORS,
            ),
        ),
        "",
        _safe_section(
            "Recent verified OHLCV rows",
            lambda: _build_recent_ohlcv_rows(resolved_ticker, analysis_date),
        ),
        "",
        _safe_section(
            "Eastmoney realtime quote",
            lambda: get_eastmoney_realtime_quote(resolved_ticker),
        ),
        "",
        _safe_section(
            "Fundamentals",
            lambda: get_fundamentals(resolved_ticker, analysis_date),
        ),
        "",
        _safe_section(
            "Balance sheet",
            lambda: get_balance_sheet(
                resolved_ticker,
                freq="quarterly",
                curr_date=analysis_date,
            ),
        ),
        "",
        _safe_section(
            "Cash flow",
            lambda: get_cashflow(
                resolved_ticker,
                freq="quarterly",
                curr_date=analysis_date,
            ),
        ),
        "",
        _safe_section(
            "Income statement",
            lambda: get_income_statement(
                resolved_ticker,
                freq="quarterly",
                curr_date=analysis_date,
            ),
        ),
        "",
        _safe_section(
            "News",
            lambda: get_news_yfinance(resolved_ticker, news_start_date, analysis_date),
        ),
        "",
        _safe_section(
            "CNINFO announcements",
            lambda: get_cninfo_announcements(
                resolved_ticker,
                announcement_start_date,
                analysis_date,
            ),
        ),
        "",
        _safe_section(
            "Eastmoney fund flow",
            lambda: _build_fund_flow_context(resolved_ticker),
        ),
        "",
        "### Data coverage gaps",
        (
            "- CNINFO announcement and Eastmoney per-stock fund-flow sources are "
            "queried when reachable."
        ),
        (
            "- Northbound flow, margin financing, short selling, block trades, "
            "Dragon-Tiger list, and institutional holding feeds are not configured."
        ),
        "- Do not claim unavailable specialist flows unless they are present above.",
    ]
    return "\n".join(sections).rstrip() + "\n"


__all__ = ["build_codex_data_context"]
