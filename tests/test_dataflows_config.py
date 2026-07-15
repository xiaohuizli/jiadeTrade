"""Focused runtime configuration tests."""

import copy

import pytest

import tradingagents.default_config as default_config
from tradingagents.dataflows.config import get_config, set_config


@pytest.mark.unit
def test_get_config_returns_an_independent_copy():
    set_config(copy.deepcopy(default_config.DEFAULT_CONFIG))
    value = get_config()
    value["news_article_limit"] = 999
    assert get_config()["news_article_limit"] != 999


@pytest.mark.unit
def test_set_config_updates_data_cache_location():
    set_config(copy.deepcopy(default_config.DEFAULT_CONFIG))
    set_config({"data_cache_dir": "D:/tmp/a-share-cache"})
    assert get_config()["data_cache_dir"] == "D:/tmp/a-share-cache"
