from __future__ import annotations

from unittest import mock

import pytest
from typer.testing import CliRunner


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("600519", "600519.SS"),
        ("688981", "688981.SS"),
        ("000001", "000001.SZ"),
        ("300750", "300750.SZ"),
        ("600519.SS", "600519.SS"),
        ("000001.sz", "000001.SZ"),
    ],
)
def test_resolve_china_a_share_ticker(raw, expected):
    from cli.main import resolve_china_a_share_ticker

    assert resolve_china_a_share_ticker(raw) == expected


@pytest.mark.unit
@pytest.mark.parametrize("raw", ["AAPL", "00700.HK", "123456", "", "../600519"])
def test_resolve_china_a_share_ticker_rejects_other_markets(raw):
    from cli.main import resolve_china_a_share_ticker

    with pytest.raises(ValueError, match="China A-share|Ticker is required"):
        resolve_china_a_share_ticker(raw)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [("000997", "000997"), ("查询000997", "000997"), ("查询 600519.SS", "600519.SS")],
)
def test_parse_simplified_query(raw, expected):
    from cli.main import parse_simplified_codex_query

    assert parse_simplified_codex_query(raw) == expected


@pytest.mark.unit
def test_parse_analysts_rejects_unknown_and_duplicates():
    from cli.main import parse_codex_analysts

    assert parse_codex_analysts("market,news") == ["market", "news"]
    with pytest.raises(ValueError, match="Unknown"):
        parse_codex_analysts("market,macro")
    with pytest.raises(ValueError, match="duplicated"):
        parse_codex_analysts("market,market")


@pytest.mark.unit
def test_root_help_exposes_only_china_codex_commands():
    import cli.main as m

    result = CliRunner().invoke(m.app, ["--help"])
    assert result.exit_code == 0
    assert "query" in result.output
    assert "codex" in result.output
    assert "screen" in result.output
    assert "analyze" not in result.output


@pytest.mark.unit
def test_codex_help_has_no_legacy_execution_modes():
    import cli.main as m

    result = CliRunner().invoke(m.app, ["codex", "--help"])
    assert result.exit_code == 0
    assert "--agent-concurrency" in result.output
    assert "--agent-timeout" in result.output
    assert "--single-agent" not in result.output
    assert "--checkpoint" not in result.output


@pytest.mark.unit
def test_codex_command_builds_context_and_runs_codex_agents():
    import cli.main as m

    markdown = "# TradingAgents Codex Multi-Agent Report: 600519.SS\n"
    with mock.patch.object(m, "build_codex_data_context", return_value="source context") as context:
        with mock.patch.object(m, "run_codex_multi_agent_analysis", return_value=markdown) as run:
            result = CliRunner().invoke(
                m.app,
                [
                    "codex", "--ticker", "600519", "--date", "2026-06-12",
                    "--analysts", "market,news", "--depth", "2",
                    "--agent-concurrency", "3", "--agent-timeout", "90",
                ],
            )

    assert result.exit_code == 0
    assert markdown.strip() in result.output
    context.assert_called_once_with(
        input_ticker="600519",
        resolved_ticker="600519.SS",
        analysis_date="2026-06-12",
    )
    assert run.call_args.kwargs["analyst_keys"] == ["market", "news"]
    assert run.call_args.kwargs["agent_concurrency"] == 3
    assert run.call_args.kwargs["agent_timeout"] == 90
    assert run.call_args.kwargs["external_data_context"] == "source context"


@pytest.mark.unit
def test_query_defaults_to_chinese_codex_multi_agent():
    import cli.main as m

    with mock.patch.object(m, "run_codex_command", return_value="# report") as run:
        result = CliRunner().invoke(m.app, ["query", "查询000997", "--date", "2026-06-12"])

    assert result.exit_code == 0
    assert run.call_args.kwargs == {
        "ticker": "000997",
        "analysis_date": "2026-06-12",
        "analysts": "market,news,fundamentals",
        "depth": 1,
        "output_language": "Chinese",
        "agent_concurrency": "2",
        "agent_timeout": None,
    }


@pytest.mark.unit
@pytest.mark.parametrize(
    ("argv", "ticker"),
    [(["000997", "--date", "2026-06-12"], "000997"), (["查询", "000997", "--date", "2026-06-12"], "000997")],
)
def test_main_rewrites_simplified_ticker(argv, ticker):
    import cli.main as m

    with mock.patch.object(m, "run_codex_command", return_value="# report") as run:
        with pytest.raises(SystemExit) as exited:
            m.main(argv)
    assert exited.value.code == 0
    assert run.call_args.kwargs["ticker"] == ticker


@pytest.mark.unit
def test_main_rewrites_low_volatility_prompt():
    import cli.main as m

    fake_result = mock.Mock()
    with mock.patch.object(m, "screen_china_a_share_low_volatility", return_value=fake_result) as screen:
        with mock.patch.object(m, "format_low_volatility_screen_markdown", return_value="# screen"):
            with pytest.raises(SystemExit) as exited:
                m.main(["查找30日K线每日波动不超过3%个股", "--date", "2026-06-12"])
    assert exited.value.code == 0
    assert screen.call_args.kwargs["days"] == 30
    assert screen.call_args.kwargs["max_daily_amplitude"] == 3.0


@pytest.mark.unit
@pytest.mark.parametrize(
    "args",
    [
        ["--agent-concurrency", "0"],
        ["--agent-concurrency", "bad"],
        ["--agent-timeout", "29"],
        ["--agent-timeout", "bad"],
    ],
)
def test_codex_rejects_invalid_agent_limits(args):
    import cli.main as m

    result = CliRunner().invoke(
        m.app,
        ["codex", "--ticker", "600519", "--date", "2026-06-12", *args],
    )
    assert result.exit_code != 0


@pytest.mark.unit
def test_codex_reports_runtime_error_without_traceback():
    import cli.main as m

    with mock.patch.object(m, "build_codex_data_context", return_value="context"):
        with mock.patch.object(m, "run_codex_multi_agent_analysis", side_effect=RuntimeError("summary failed")):
            result = CliRunner().invoke(
                m.app, ["codex", "--ticker", "600519", "--date", "2026-06-12"]
            )
    assert result.exit_code != 0
    assert "summary failed" in result.output
    assert "Traceback" not in result.output


@pytest.mark.unit
def test_screen_command_prints_markdown():
    import cli.main as m

    fake_result = mock.Mock()
    with mock.patch.object(m, "screen_china_a_share_low_volatility", return_value=fake_result):
        with mock.patch.object(m, "format_low_volatility_screen_markdown", return_value="# screen"):
            result = CliRunner().invoke(
                m.app,
                ["screen", "low-volatility", "--date", "2026-06-12", "--days", "20"],
            )
    assert result.exit_code == 0
    assert "# screen" in result.output
