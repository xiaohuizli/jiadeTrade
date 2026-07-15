"""Yahoo Finance company-news adapter used by the A-share context builder."""

from __future__ import annotations

from datetime import datetime, timedelta

import yfinance as yf

from .config import get_config
from .stockstats_utils import yf_retry


def _article(article: dict) -> tuple[str, str, str, str, datetime | None]:
    content = article.get("content", article)
    provider = content.get("provider") or {}
    url = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
    published = content.get("pubDate")
    parsed = None
    if published:
        try:
            parsed = datetime.fromisoformat(str(published).replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except ValueError:
            pass
    return (
        str(content.get("title") or "No title"),
        str(content.get("summary") or ""),
        str(provider.get("displayName") or content.get("publisher") or "Unknown"),
        str(url.get("url") if isinstance(url, dict) else content.get("link") or ""),
        parsed,
    )


def get_news_yfinance(ticker: str, start_date: str, end_date: str) -> str:
    """Return bounded company news with a historical-date look-ahead guard."""
    limit = int(get_config()["news_article_limit"])
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
    try:
        news = yf_retry(lambda: yf.Ticker(ticker).get_news(count=limit)) or []
    except Exception as exc:  # noqa: BLE001 - provider detail belongs in context
        return f"Error fetching news for {ticker}: {exc}"

    lines: list[str] = []
    for raw in news:
        title, summary, publisher, link, published = _article(raw)
        if published is not None and not (start <= published <= end):
            continue
        lines.append(f"### {title} (source: {publisher})")
        if summary:
            lines.append(summary)
        if link:
            lines.append(f"Link: {link}")
        lines.append("")
    if not lines:
        return f"No news found for {ticker} between {start_date} and {end_date}"
    return f"## {ticker} News, from {start_date} to {end_date}:\n\n" + "\n".join(lines)


__all__ = ["get_news_yfinance"]
