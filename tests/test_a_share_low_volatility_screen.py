"""Tests for deterministic China A-share low-volatility screening."""

import pytest


@pytest.mark.unit
def test_daily_amplitude_uses_previous_close_denominator():
    from tradingagents.screening.a_share_low_volatility import daily_amplitude_pct

    assert daily_amplitude_pct(high=10.6, low=10.0, previous_close=10.0) == pytest.approx(6.0)
    assert daily_amplitude_pct(high=10.6, low=10.0, previous_close=20.0) == pytest.approx(3.0)


@pytest.mark.unit
@pytest.mark.parametrize("high,low,previous_close", [(0, 1, 1), (1, 0, 1), (1, 1, 0)])
def test_daily_amplitude_rejects_non_positive_inputs(high, low, previous_close):
    from tradingagents.screening.a_share_low_volatility import daily_amplitude_pct

    with pytest.raises(ValueError, match="positive"):
        daily_amplitude_pct(high=high, low=low, previous_close=previous_close)


def _ohlcv_rows(closes, high_offset=0.1, low_offset=0.1):
    rows = []
    for index, close in enumerate(closes, start=1):
        rows.append(
            {
                "date": f"2026-05-{index:02d}",
                "open": close,
                "high": close + high_offset,
                "low": close - low_offset,
                "close": close,
                "volume": 1000 + index,
            }
        )
    return rows


@pytest.mark.unit
def test_evaluate_stock_matches_when_all_rows_are_within_threshold():
    from tradingagents.screening.a_share_low_volatility import (
        AShareStock,
        evaluate_low_volatility_stock,
    )

    stock = AShareStock(code="000001", ticker="000001.SZ", market="SZ", name="Ping An Bank")
    result = evaluate_low_volatility_stock(
        stock=stock,
        ohlcv_rows=_ohlcv_rows([10.0, 10.1, 10.2, 10.3]),
        days=3,
        max_daily_amplitude=3.0,
    )

    assert result is not None
    assert result.ticker == "000001.SZ"
    assert result.valid_days == 3
    assert result.last_close == pytest.approx(10.3)
    assert result.max_daily_amplitude_pct <= 3.0


@pytest.mark.unit
def test_evaluate_stock_rejects_when_any_evaluated_row_exceeds_threshold():
    from tradingagents.screening.a_share_low_volatility import (
        AShareStock,
        evaluate_low_volatility_stock,
    )

    stock = AShareStock(code="000002", ticker="000002.SZ", market="SZ", name="Wide Stock")
    rows = _ohlcv_rows([10.0, 10.1, 10.2, 10.3])
    rows[-1]["high"] = 10.6
    rows[-1]["low"] = 10.0

    assert evaluate_low_volatility_stock(
        stock=stock,
        ohlcv_rows=rows,
        days=3,
        max_daily_amplitude=3.0,
    ) is None


@pytest.mark.unit
def test_evaluate_stock_skips_when_valid_window_is_too_short():
    from tradingagents.screening.a_share_low_volatility import (
        AShareStock,
        evaluate_low_volatility_stock,
    )

    stock = AShareStock(code="000003", ticker="000003.SZ", market="SZ", name="Short Stock")

    assert evaluate_low_volatility_stock(
        stock=stock,
        ohlcv_rows=_ohlcv_rows([10.0, 10.1]),
        days=3,
        max_daily_amplitude=3.0,
    ) is None


@pytest.mark.unit
def test_run_low_volatility_screen_sorts_limits_and_counts_skips():
    from tradingagents.screening.a_share_low_volatility import (
        AShareStock,
        run_low_volatility_screen,
    )

    stocks = [
        AShareStock(code="000002", ticker="000002.SZ", market="SZ", name="Wider"),
        AShareStock(code="000001", ticker="000001.SZ", market="SZ", name="Tighter"),
        AShareStock(code="000003", ticker="000003.SZ", market="SZ", name="Missing"),
        AShareStock(code="000004", ticker="000004.SZ", market="SZ", name="Short"),
    ]

    def fetch_rows(stock):
        if stock.code == "000003":
            raise RuntimeError("missing data")
        if stock.code == "000004":
            return _ohlcv_rows([10.0, 10.1])
        offset = 0.05 if stock.code == "000001" else 0.1
        return _ohlcv_rows([10.0, 10.1, 10.2, 10.3], high_offset=offset, low_offset=offset)

    result = run_low_volatility_screen(
        stocks=stocks,
        fetch_ohlcv_rows=fetch_rows,
        analysis_date="2026-06-16",
        days=3,
        max_daily_amplitude=3.0,
        limit=1,
        max_workers=2,
    )

    assert result.evaluated_count == 2
    assert result.skipped_count == 2
    assert result.total_count == 4
    assert [match.ticker for match in result.matches] == ["000001.SZ"]


@pytest.mark.unit
def test_format_low_volatility_screen_markdown_includes_formula_and_rows():
    from tradingagents.screening.a_share_low_volatility import (
        LowVolatilityMatch,
        LowVolatilityScreenResult,
        format_low_volatility_screen_markdown,
    )

    result = LowVolatilityScreenResult(
        analysis_date="2026-06-16",
        days=30,
        max_daily_amplitude=3.0,
        total_count=2,
        evaluated_count=1,
        skipped_count=1,
        matches=[
            LowVolatilityMatch(
                code="000001",
                ticker="000001.SZ",
                market="SZ",
                name="Ping An Bank",
                last_close=12.34,
                max_daily_amplitude_pct=2.81,
                avg_daily_amplitude_pct=1.42,
                valid_days=30,
            )
        ],
    )

    markdown = format_low_volatility_screen_markdown(result)

    assert markdown.startswith("# A-share Low-volatility Screen")
    assert "**Formula:** (High - Low) / Previous Close * 100" in markdown
    assert "**Coverage:** evaluated 1 / 2 stocks; skipped 1" in markdown
    assert "| 000001.SZ | Ping An Bank | SZ | 12.34 | 2.81% | 1.42% | 30 |" in markdown


@pytest.mark.unit
def test_format_low_volatility_screen_markdown_reports_no_matches():
    from tradingagents.screening.a_share_low_volatility import (
        LowVolatilityScreenResult,
        format_low_volatility_screen_markdown,
    )

    result = LowVolatilityScreenResult(
        analysis_date="2026-06-16",
        days=30,
        max_daily_amplitude=3.0,
        total_count=2,
        evaluated_count=2,
        skipped_count=0,
        matches=[],
    )

    assert "No matching A-share stocks found." in format_low_volatility_screen_markdown(result)


@pytest.mark.unit
def test_screen_china_a_share_low_volatility_uses_dataflow_adapters(monkeypatch):
    from tradingagents.screening import a_share_low_volatility as screen

    monkeypatch.setattr(
        screen,
        "list_china_a_share_stocks",
        lambda: [
            {"code": "000001", "ticker": "000001.SZ", "market": "SZ", "name": "Ping An Bank"},
        ],
    )
    calls = {}

    def fake_daily_ohlcv(ticker, end_date, rows):
        calls["ticker"] = ticker
        calls["end_date"] = end_date
        calls["rows"] = rows
        return _ohlcv_rows([10.0, 10.1, 10.2, 10.3])

    monkeypatch.setattr(screen, "get_china_a_share_daily_ohlcv", fake_daily_ohlcv)

    result = screen.screen_china_a_share_low_volatility(
        analysis_date="2026-06-16",
        days=3,
        max_daily_amplitude=3.0,
        limit=10,
        max_workers=2,
    )

    assert calls == {"ticker": "000001.SZ", "end_date": "2026-06-16", "rows": 4}
    assert [match.ticker for match in result.matches] == ["000001.SZ"]
