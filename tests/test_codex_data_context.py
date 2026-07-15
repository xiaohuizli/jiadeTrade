"""Tests for source-backed Codex prompt data context."""

import pytest


def _stub_financial_context(monkeypatch, module, value="provider output"):
    for name in (
        "get_fundamentals",
        "get_balance_sheet",
        "get_cashflow",
        "get_income_statement",
        "get_news_yfinance",
    ):
        monkeypatch.setattr(module, name, lambda *args, _value=value, **kwargs: _value)


@pytest.mark.unit
def test_build_codex_data_context_includes_recent_ohlcv_rows(monkeypatch):
    import pandas as pd
    import tradingagents.codex.data_context as data_context

    def fake_load_ohlcv(symbol, curr_date):
        assert symbol == "000997.SZ"
        assert curr_date == "2026-06-15"
        return pd.DataFrame(
            [
                {
                    "Date": "2026-06-11",
                    "Open": 17.95,
                    "High": 18.05,
                    "Low": 17.20,
                    "Close": 17.33,
                    "Volume": 17000000,
                },
                {
                    "Date": "2026-06-12",
                    "Open": 17.49,
                    "High": 18.04,
                    "Low": 17.42,
                    "Close": 17.84,
                    "Volume": 18631360,
                },
            ]
        )

    monkeypatch.setattr(data_context, "load_ohlcv", fake_load_ohlcv)
    monkeypatch.setattr(
        data_context,
        "build_verified_market_snapshot",
        lambda *args, **kwargs: "## Verified market data snapshot\nClose | 17.84",
    )
    _stub_financial_context(monkeypatch, data_context)

    context = data_context.build_codex_data_context(
        input_ticker="000997",
        resolved_ticker="000997.SZ",
        analysis_date="2026-06-15",
    )

    assert "### Recent verified OHLCV rows" in context
    assert "| Date | Open | High | Low | Close | Volume |" in context
    assert "| 2026-06-11 | 17.95 | 18.05 | 17.20 | 17.33 | 17000000 |" in context
    assert "| 2026-06-12 | 17.49 | 18.04 | 17.42 | 17.84 | 18631360 |" in context


@pytest.mark.unit
def test_build_codex_data_context_combines_market_fundamentals_news_and_gaps(monkeypatch):
    import tradingagents.codex.data_context as data_context

    def fake_snapshot(symbol, curr_date, look_back_days=30, indicators=None):
        assert symbol == "000997.SZ"
        assert curr_date == "2026-06-15"
        assert look_back_days == 30
        return "## Verified market data snapshot\nClose | 17.84\nVolume | 18631360"

    monkeypatch.setattr(data_context, "build_verified_market_snapshot", fake_snapshot)
    monkeypatch.setattr(data_context, "get_fundamentals", lambda *a, **k: "# Company Fundamentals\nPE Ratio (TTM): 18.58")
    monkeypatch.setattr(data_context, "get_balance_sheet", lambda *a, **k: "# Balance Sheet data")
    monkeypatch.setattr(data_context, "get_cashflow", lambda *a, **k: "# Cash Flow data")
    monkeypatch.setattr(data_context, "get_income_statement", lambda *a, **k: "# Income Statement data")
    monkeypatch.setattr(data_context, "get_news_yfinance", lambda *a, **k: "No news found for 000997.SZ")
    monkeypatch.setattr(
        data_context,
        "get_eastmoney_realtime_quote",
        lambda *args, **kwargs: "## Eastmoney realtime quote\nLatest price: 18.21\nVolume: 143146",
    )
    monkeypatch.setattr(
        data_context,
        "get_cninfo_announcements",
        lambda *args, **kwargs: "## CNINFO official announcements\nNo CNINFO announcements found",
    )
    monkeypatch.setattr(
        data_context,
        "get_eastmoney_fund_flow",
        lambda *args, **kwargs: "## Eastmoney fund flow\nMain net inflow: 10401498.0",
    )

    context = data_context.build_codex_data_context(
        input_ticker="000997",
        resolved_ticker="000997.SZ",
        analysis_date="2026-06-15",
    )

    assert "## Source-backed China A-share Data Context" in context
    assert "Input ticker: 000997" in context
    assert "Resolved ticker: 000997.SZ" in context
    assert "Close | 17.84" in context
    assert "Volume | 18631360" in context
    assert "PE Ratio (TTM): 18.58" in context
    assert "Balance Sheet data" in context
    assert "Cash Flow data" in context
    assert "Income Statement data" in context
    assert "No news found for 000997.SZ" in context
    assert "Eastmoney realtime quote" in context
    assert "Latest price: 18.21" in context
    assert "CNINFO official announcements" in context
    assert "Eastmoney fund flow" in context
    assert "Main net inflow: 10401498.0" in context
    assert "Northbound flow, margin financing, short selling, block trades" in context


@pytest.mark.unit
def test_build_codex_data_context_records_source_failures_without_crashing(monkeypatch):
    import tradingagents.codex.data_context as data_context

    def fake_snapshot(symbol, curr_date, look_back_days=30, indicators=None):
        raise RuntimeError("market unavailable")

    def unavailable(name):
        def raise_unavailable(*args, **kwargs):
            raise RuntimeError(f"{name} unavailable")
        return raise_unavailable

    monkeypatch.setattr(data_context, "build_verified_market_snapshot", fake_snapshot)
    monkeypatch.setattr(data_context, "get_fundamentals", unavailable("get_fundamentals"))
    monkeypatch.setattr(data_context, "get_balance_sheet", unavailable("get_balance_sheet"))
    monkeypatch.setattr(data_context, "get_cashflow", unavailable("get_cashflow"))
    monkeypatch.setattr(data_context, "get_income_statement", unavailable("get_income_statement"))
    monkeypatch.setattr(data_context, "get_news_yfinance", unavailable("get_news"))
    monkeypatch.setattr(data_context, "get_eastmoney_realtime_quote", unavailable("quote"))
    monkeypatch.setattr(data_context, "get_cninfo_announcements", unavailable("announcements"))
    monkeypatch.setattr(data_context, "get_eastmoney_fund_flow", unavailable("fund flow"))

    context = data_context.build_codex_data_context(
        input_ticker="000997",
        resolved_ticker="000997.SZ",
        analysis_date="2026-06-15",
    )

    assert "Market snapshot unavailable: market unavailable" in context
    assert "Fundamentals unavailable: get_fundamentals unavailable" in context
    assert "Balance sheet unavailable: get_balance_sheet unavailable" in context
    assert "Cash flow unavailable: get_cashflow unavailable" in context
    assert "Income statement unavailable: get_income_statement unavailable" in context
    assert "News unavailable: get_news unavailable" in context
    assert "Eastmoney realtime quote unavailable" in context
    assert "CNINFO announcements unavailable" in context
    assert "Eastmoney fund flow unavailable" in context


@pytest.mark.unit
def test_build_codex_data_context_falls_back_when_fund_flow_is_unavailable(monkeypatch):
    import tradingagents.codex.data_context as data_context

    monkeypatch.setattr(
        data_context,
        "build_verified_market_snapshot",
        lambda *args, **kwargs: "## Verified market data snapshot\n| mfi | 0.13 |\n| vwma | 20.93 |",
    )
    monkeypatch.setattr(data_context, "load_ohlcv", lambda *args, **kwargs: None)
    _stub_financial_context(monkeypatch, data_context)
    monkeypatch.setattr(
        data_context,
        "get_eastmoney_realtime_quote",
        lambda *args, **kwargs: (
            "## Tencent realtime quote for 000997.SZ\n"
            "| Field | Value |\n"
            "| Volume (hands) | 154,994.00 |\n"
            "| Turnover amount | 283,816,994.00 |"
        ),
    )
    monkeypatch.setattr(data_context, "get_cninfo_announcements", lambda *args, **kwargs: "No announcements")

    def unavailable_fund_flow(*args, **kwargs):
        raise RuntimeError("fund-flow provider unavailable")

    monkeypatch.setattr(data_context, "get_eastmoney_fund_flow", unavailable_fund_flow)

    context = data_context.build_codex_data_context(
        input_ticker="000997",
        resolved_ticker="000997.SZ",
        analysis_date="2026-06-15",
    )

    assert "### Eastmoney fund flow" in context
    assert "Eastmoney fund flow unavailable: fund-flow provider unavailable" in context
    assert "Fallback funds context from realtime quote" in context
    assert "Volume (hands) | 154,994.00" in context
    assert "Turnover amount | 283,816,994.00" in context
    assert "MFI/VWMA are included in the Market snapshot section" in context
