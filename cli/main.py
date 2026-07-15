"""China A-share command line interface backed exclusively by Codex CLI."""

from __future__ import annotations

import datetime
import os
import re
import sys
from typing import Optional

import click
import typer

from tradingagents.codex import run_codex_multi_agent_analysis
from tradingagents.codex.data_context import build_codex_data_context
from tradingagents.screening.a_share_low_volatility import (
    format_low_volatility_screen_markdown,
    screen_china_a_share_low_volatility,
)

app = typer.Typer(
    name="TradingAgents",
    help="China A-share research powered by Codex CLI.",
    add_completion=True,
)
screen_app = typer.Typer(help="Deterministic China A-share screening commands.")
app.add_typer(screen_app, name="screen")

CODEX_ANALYST_KEYS = {"market", "social", "news", "fundamentals"}
SHANGHAI_A_SHARE_PREFIXES = ("600", "601", "603", "605", "688")
SHENZHEN_A_SHARE_PREFIXES = ("000", "001", "002", "003", "300", "301")
SIMPLIFIED_QUERY_PREFIXES = ("查询", "查詢", "查")
SIMPLIFIED_QUERY_RE = re.compile(
    r"^(?:查询|查詢|查)?\s*[:：]?\s*([0-9]{6}(?:\.(?:SS|SZ|ss|sz))?)$"
)
LOW_VOLATILITY_THRESHOLD_RE = re.compile(
    r"(?:不超过|没超过|低于|小于|<=?)\s*(\d+(?:\.\d+)?)\s*(?:%|个点|点)"
)
LOW_VOLATILITY_DAYS_RE = re.compile(r"(\d+)\s*(?:日|天)")


def resolve_china_a_share_ticker(raw: str) -> str:
    """Resolve a supported six-digit A-share code to a Yahoo ticker."""
    ticker = raw.strip().upper()
    if not ticker:
        raise ValueError("Ticker is required.")
    if len(ticker) == 9 and ticker[:6].isdigit() and ticker[6:] in (".SS", ".SZ"):
        return ticker
    if len(ticker) == 6 and ticker.isdigit():
        if ticker.startswith(SHANGHAI_A_SHARE_PREFIXES):
            return f"{ticker}.SS"
        if ticker.startswith(SHENZHEN_A_SHARE_PREFIXES):
            return f"{ticker}.SZ"
    raise ValueError(
        "Only China A-share tickers are supported. "
        "Use examples like 600519, 600519.SS, 000001, or 000001.SZ."
    )


def parse_simplified_codex_query(raw: str) -> str:
    """Extract and validate a ticker from simplified Chinese query text."""
    match = SIMPLIFIED_QUERY_RE.match(raw.strip())
    if not match:
        raise ValueError(
            "Simplified query only supports China A-share tickers. "
            "Use examples like 000997, 查询000997, 600519, or 查询600519.SS."
        )
    ticker = match.group(1).upper()
    resolve_china_a_share_ticker(ticker)
    return ticker


def parse_codex_analysts(raw: str) -> list[str]:
    analysts = [part.strip().lower() for part in raw.split(",") if part.strip()]
    if not analysts:
        raise ValueError("At least one analyst key is required.")
    if len(set(analysts)) != len(analysts):
        raise ValueError("Analyst keys must not be duplicated.")
    unknown = [item for item in analysts if item not in CODEX_ANALYST_KEYS]
    if unknown:
        valid = ", ".join(sorted(CODEX_ANALYST_KEYS))
        raise ValueError(f"Unknown analyst key(s): {', '.join(unknown)}. Valid keys: {valid}.")
    return analysts


def validate_codex_date(raw: str) -> str:
    try:
        parsed = datetime.datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Analysis date must use YYYY-MM-DD format.") from exc
    if parsed > datetime.date.today():
        raise ValueError("Analysis date cannot be in the future.")
    return raw


def default_codex_agent_timeout() -> int:
    raw = os.environ.get("TRADINGAGENTS_CODEX_AGENT_TIMEOUT", "600")
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError("TRADINGAGENTS_CODEX_AGENT_TIMEOUT must be an integer.") from exc


def _parse_positive_int(raw: str, label: str, minimum: int) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{label} must be an integer.") from exc
    if value < minimum:
        raise ValueError(f"{label} must be at least {minimum}.")
    return value


def run_codex_command(
    *,
    ticker: str,
    analysis_date: str,
    analysts: str,
    depth: int,
    output_language: str,
    agent_concurrency: str,
    agent_timeout: Optional[str],
) -> str:
    """Validate input, build source context, and run the Codex agent team."""
    if depth < 1:
        raise ValueError("Research depth must be at least 1.")
    input_ticker = ticker.strip().upper()
    resolved_ticker = resolve_china_a_share_ticker(ticker)
    validated_date = validate_codex_date(analysis_date)
    selected_analysts = parse_codex_analysts(analysts)
    concurrency = _parse_positive_int(agent_concurrency, "Agent concurrency", 1)
    timeout = _parse_positive_int(
        agent_timeout if agent_timeout is not None else str(default_codex_agent_timeout()),
        "Agent timeout",
        30,
    )
    data_context = build_codex_data_context(
        input_ticker=input_ticker,
        resolved_ticker=resolved_ticker,
        analysis_date=validated_date,
    )
    return run_codex_multi_agent_analysis(
        input_ticker=input_ticker,
        resolved_ticker=resolved_ticker,
        analysis_date=validated_date,
        analyst_keys=selected_analysts,
        depth=depth,
        output_language=output_language,
        agent_concurrency=concurrency,
        agent_timeout=timeout,
        external_data_context=data_context,
    )


def _parse_low_volatility_screen_prompt(raw: str) -> tuple[str, str] | None:
    prompt = re.sub(r"\s+", "", raw)
    if not prompt or not any(term in prompt for term in ("波动", "振幅")):
        return None
    if not any(term in prompt for term in ("股", "票")):
        return None
    days_match = LOW_VOLATILITY_DAYS_RE.search(prompt)
    if days_match:
        days = days_match.group(1)
    elif "近一个月" in prompt or "一个月" in prompt:
        days = "30"
    else:
        return None
    threshold_match = LOW_VOLATILITY_THRESHOLD_RE.search(prompt)
    return (days, threshold_match.group(1)) if threshold_match else None


def _rewrite_low_volatility_screen_argv(argv: list[str]) -> list[str] | None:
    option_start = next((i for i, arg in enumerate(argv) if arg.startswith("-")), len(argv))
    parsed = _parse_low_volatility_screen_prompt("".join(argv[:option_start]))
    if parsed is None:
        return None
    days, threshold = parsed
    return [
        "screen", "low-volatility", "--days", days,
        "--max-daily-amplitude", threshold, *argv[option_start:],
    ]


@screen_app.command("low-volatility")
def screen_low_volatility(
    analysis_date: str = typer.Option(
        datetime.date.today().isoformat(), "--date", "-d",
        help="Analysis date in YYYY-MM-DD format. Defaults to today.",
    ),
    days: int = typer.Option(30, "--days", min=1),
    max_daily_amplitude: float = typer.Option(3.0, "--max-daily-amplitude", min=0.0001),
    limit: int = typer.Option(50, "--limit", min=1),
) -> None:
    """Find A-shares whose recent daily K-line amplitude stayed below a threshold."""
    try:
        result = screen_china_a_share_low_volatility(
            analysis_date=validate_codex_date(analysis_date),
            days=days,
            max_daily_amplitude=max_daily_amplitude,
            limit=limit,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    typer.echo(format_low_volatility_screen_markdown(result))


def _execute_query(
    *, ticker: str, analysis_date: str, analysts: str, depth: int,
    output_language: str, agent_concurrency: str, agent_timeout: Optional[str],
) -> None:
    try:
        markdown = run_codex_command(
            ticker=ticker,
            analysis_date=analysis_date,
            analysts=analysts,
            depth=depth,
            output_language=output_language,
            agent_concurrency=agent_concurrency,
            agent_timeout=agent_timeout,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    typer.echo(markdown)


@app.command()
def query(
    query_text: str = typer.Argument(..., help="Ticker query, e.g. 000997 or 查询000997."),
    analysis_date: str = typer.Option(datetime.date.today().isoformat(), "--date", "-d"),
    analysts: str = typer.Option("market,news,fundamentals", "--analysts"),
    depth: int = typer.Option(1, "--depth", min=1),
    output_language: str = typer.Option("Chinese", "--output-language"),
    agent_concurrency: str = typer.Option("2", "--agent-concurrency"),
    agent_timeout: Optional[str] = typer.Option(None, "--agent-timeout"),
) -> None:
    """Run a simplified China A-share Codex query and print Markdown."""
    try:
        ticker = parse_simplified_codex_query(query_text)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    _execute_query(
        ticker=ticker, analysis_date=analysis_date, analysts=analysts, depth=depth,
        output_language=output_language, agent_concurrency=agent_concurrency,
        agent_timeout=agent_timeout,
    )


@app.command()
def codex(
    ticker: str = typer.Option(..., "--ticker", "-t"),
    analysis_date: str = typer.Option(..., "--date", "-d"),
    analysts: str = typer.Option("market,social,news,fundamentals", "--analysts"),
    depth: int = typer.Option(1, "--depth", min=1),
    output_language: str = typer.Option("Chinese", "--output-language"),
    agent_concurrency: str = typer.Option("2", "--agent-concurrency"),
    agent_timeout: Optional[str] = typer.Option(None, "--agent-timeout"),
) -> None:
    """Analyze one China A-share with independent Codex CLI agents."""
    _execute_query(
        ticker=ticker, analysis_date=analysis_date, analysts=analysts, depth=depth,
        output_language=output_language, agent_concurrency=agent_concurrency,
        agent_timeout=agent_timeout,
    )


def _rewrite_simplified_query_argv(argv: list[str]) -> list[str]:
    if not argv or argv[0] in {"screen", "query", "codex"}:
        return argv
    screen_argv = _rewrite_low_volatility_screen_argv(argv)
    if screen_argv is not None:
        return screen_argv
    if argv[0] in SIMPLIFIED_QUERY_PREFIXES and len(argv) >= 2:
        return ["query", argv[1], *argv[2:]]
    if SIMPLIFIED_QUERY_RE.match(argv[0].strip()) or argv[0].startswith(SIMPLIFIED_QUERY_PREFIXES):
        return ["query", argv[0], *argv[1:]]
    return argv


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    app(args=_rewrite_simplified_query_argv(args))


if __name__ == "__main__":
    main()
