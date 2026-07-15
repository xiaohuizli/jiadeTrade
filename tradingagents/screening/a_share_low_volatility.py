"""Deterministic China A-share low-volatility screening."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from enum import Enum
from typing import Any

from tradingagents.dataflows.china_a_share import (
    get_china_a_share_daily_ohlcv,
    list_china_a_share_stocks,
)


@dataclass(frozen=True)
class AShareStock:
    code: str
    ticker: str
    market: str
    name: str


@dataclass(frozen=True)
class LowVolatilityMatch:
    code: str
    ticker: str
    market: str
    name: str
    last_close: float
    max_daily_amplitude_pct: float
    avg_daily_amplitude_pct: float
    valid_days: int


@dataclass(frozen=True)
class LowVolatilityScreenResult:
    analysis_date: str
    days: int
    max_daily_amplitude: float
    total_count: int
    evaluated_count: int
    skipped_count: int
    matches: list[LowVolatilityMatch]


class _EvaluationStatus(str, Enum):
    MATCH = "match"
    REJECTED = "rejected"
    INSUFFICIENT_DATA = "insufficient_data"


@dataclass(frozen=True)
class _EvaluationOutcome:
    status: _EvaluationStatus
    match: LowVolatilityMatch | None = None


def daily_amplitude_pct(*, high: float, low: float, previous_close: float) -> float:
    """Calculate daily K-line amplitude as (high - low) / previous close."""
    if high <= 0 or low <= 0 or previous_close <= 0:
        raise ValueError("High, low, and previous close must be positive.")
    return (high - low) / previous_close * 100


def _as_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def evaluate_low_volatility_stock(
    *,
    stock: AShareStock,
    ohlcv_rows: list[dict[str, Any]],
    days: int,
    max_daily_amplitude: float,
) -> LowVolatilityMatch | None:
    outcome = _evaluate_low_volatility_stock(
        stock=stock,
        ohlcv_rows=ohlcv_rows,
        days=days,
        max_daily_amplitude=max_daily_amplitude,
    )
    return outcome.match


def _evaluate_low_volatility_stock(
    *,
    stock: AShareStock,
    ohlcv_rows: list[dict[str, Any]],
    days: int,
    max_daily_amplitude: float,
) -> _EvaluationOutcome:
    rows = sorted(ohlcv_rows, key=lambda row: str(row.get("date") or ""))
    evaluated: list[tuple[dict[str, Any], float]] = []
    previous_close: float | None = None

    for row in rows:
        high = _as_float(row.get("high"))
        low = _as_float(row.get("low"))
        close = _as_float(row.get("close"))
        if high is None or low is None or close is None:
            continue
        if previous_close is not None:
            amplitude = daily_amplitude_pct(
                high=high,
                low=low,
                previous_close=previous_close,
            )
            evaluated.append((row, amplitude))
        previous_close = close

    window = evaluated[-days:]
    if len(window) < days:
        return _EvaluationOutcome(_EvaluationStatus.INSUFFICIENT_DATA)

    amplitudes = [amplitude for _, amplitude in window]
    if max(amplitudes) > max_daily_amplitude:
        return _EvaluationOutcome(_EvaluationStatus.REJECTED)

    last_row = window[-1][0]
    last_close = _as_float(last_row.get("close"))
    if last_close is None:
        return _EvaluationOutcome(_EvaluationStatus.INSUFFICIENT_DATA)

    return _EvaluationOutcome(
        _EvaluationStatus.MATCH,
        LowVolatilityMatch(
            code=stock.code,
            ticker=stock.ticker,
            market=stock.market,
            name=stock.name,
            last_close=last_close,
            max_daily_amplitude_pct=max(amplitudes),
            avg_daily_amplitude_pct=sum(amplitudes) / len(amplitudes),
            valid_days=len(window),
        ),
    )


def run_low_volatility_screen(
    *,
    stocks: list[AShareStock],
    fetch_ohlcv_rows,
    analysis_date: str,
    days: int,
    max_daily_amplitude: float,
    limit: int,
    max_workers: int = 1,
) -> LowVolatilityScreenResult:
    matches: list[LowVolatilityMatch] = []
    evaluated_count = 0
    skipped_count = 0

    def evaluate(stock: AShareStock) -> _EvaluationOutcome:
        try:
            rows = fetch_ohlcv_rows(stock)
        except Exception:  # noqa: BLE001 - keep screening other stocks
            return _EvaluationOutcome(_EvaluationStatus.INSUFFICIENT_DATA)
        return _evaluate_low_volatility_stock(
            stock=stock,
            ohlcv_rows=rows,
            days=days,
            max_daily_amplitude=max_daily_amplitude,
        )

    def record(outcome: _EvaluationOutcome) -> None:
        nonlocal evaluated_count, skipped_count
        if outcome.status == _EvaluationStatus.INSUFFICIENT_DATA:
            skipped_count += 1
            return
        evaluated_count += 1
        if outcome.match is not None:
            matches.append(outcome.match)

    worker_count = max(1, min(int(max_workers), len(stocks) or 1))
    if worker_count == 1:
        for stock in stocks:
            record(evaluate(stock))
    else:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(evaluate, stock) for stock in stocks]
            for future in as_completed(futures):
                record(future.result())

    matches.sort(key=lambda item: (item.max_daily_amplitude_pct, item.ticker))
    return LowVolatilityScreenResult(
        analysis_date=analysis_date,
        days=days,
        max_daily_amplitude=max_daily_amplitude,
        total_count=len(stocks),
        evaluated_count=evaluated_count,
        skipped_count=skipped_count,
        matches=matches[:limit],
    )


def screen_china_a_share_low_volatility(
    *,
    analysis_date: str,
    days: int,
    max_daily_amplitude: float,
    limit: int,
    max_workers: int = 24,
) -> LowVolatilityScreenResult:
    stocks = [
        AShareStock(
            code=item["code"],
            ticker=item["ticker"],
            market=item["market"],
            name=item["name"],
        )
        for item in list_china_a_share_stocks()
    ]
    return run_low_volatility_screen(
        stocks=stocks,
        fetch_ohlcv_rows=lambda stock: get_china_a_share_daily_ohlcv(
            stock.ticker,
            analysis_date,
            rows=days + 1,
        ),
        analysis_date=analysis_date,
        days=days,
        max_daily_amplitude=max_daily_amplitude,
        limit=limit,
        max_workers=max_workers,
    )


def _fmt_number(value: float) -> str:
    return f"{value:.2f}"


def format_low_volatility_screen_markdown(result: LowVolatilityScreenResult) -> str:
    lines = [
        "# A-share Low-volatility Screen",
        "",
        f"**Analysis date:** {result.analysis_date}",
        f"**Window:** {result.days} valid trading days",
        f"**Daily amplitude threshold:** <= {result.max_daily_amplitude:.2f}%",
        "**Formula:** (High - Low) / Previous Close * 100",
        (
            f"**Coverage:** evaluated {result.evaluated_count} / "
            f"{result.total_count} stocks; skipped {result.skipped_count}"
        ),
        "",
    ]
    if not result.matches:
        lines.append("No matching A-share stocks found.")
        return "\n".join(lines)

    lines.extend(
        [
            "| Ticker | Name | Market | Last close | Max daily amplitude | Avg daily amplitude | Valid days |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    for match in result.matches:
        lines.append(
            f"| {match.ticker} | {match.name} | {match.market} | "
            f"{_fmt_number(match.last_close)} | "
            f"{_fmt_number(match.max_daily_amplitude_pct)}% | "
            f"{_fmt_number(match.avg_daily_amplitude_pct)}% | "
            f"{match.valid_days} |"
        )
    return "\n".join(lines)
