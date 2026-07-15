"""Small runtime configuration for the China A-share data pipeline."""

from __future__ import annotations

import os
from pathlib import Path

_HOME = Path.home() / ".tradingagents"

DEFAULT_CONFIG = {
    "data_cache_dir": os.environ.get(
        "TRADINGAGENTS_DATA_CACHE_DIR", str(_HOME / "cache")
    ),
    "news_article_limit": int(os.environ.get("TRADINGAGENTS_NEWS_ARTICLE_LIMIT", "20")),
    "global_news_article_limit": 10,
    "global_news_lookback_days": 7,
    "global_news_queries": [],
}
