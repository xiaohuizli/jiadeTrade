"""Tests for China A-share announcement and fund-flow dataflows."""

import pytest


@pytest.mark.unit
def test_get_cninfo_announcements_renders_recent_announcements(monkeypatch):
    from tradingagents.dataflows import china_a_share

    calls = {}

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        calls["index_url"] = url
        return FakeResponse(
            {
                "stockList": [
                    {
                        "code": "000997",
                        "orgId": "gssz0000997",
                        "zwjc": "新大陆",
                    }
                ]
            }
        )

    def fake_post(url, data=None, **kwargs):
        calls["query_url"] = url
        calls["query_data"] = data
        return FakeResponse(
            {
                "announcements": [
                    {
                        "secName": "新大陆",
                        "announcementTitle": "2025年年度报告",
                        "announcementTime": 1772380800000,
                        "adjunctUrl": "finalpage/2026-03-02/123.PDF",
                    }
                ]
            }
        )

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)
    monkeypatch.setattr(china_a_share.requests, "post", fake_post)

    result = china_a_share.get_cninfo_announcements(
        "000997.SZ",
        "2026-01-01",
        "2026-06-15",
        limit=5,
    )

    assert "## CNINFO official announcements for 000997.SZ" in result
    assert "2025年年度报告" in result
    assert "新大陆" in result
    assert "http://static.cninfo.com.cn/finalpage/2026-03-02/123.PDF" in result
    assert calls["query_data"]["stock"] == "000997,gssz0000997"
    assert calls["query_data"]["seDate"] == "2026-01-01~2026-06-15"
    assert calls["query_data"]["pageSize"] == "5"


@pytest.mark.unit
def test_get_cninfo_announcements_reports_empty_result(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    monkeypatch.setattr(
        china_a_share.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(
            {"stockList": [{"code": "000997", "orgId": "gssz0000997", "zwjc": "新大陆"}]}
        ),
    )
    monkeypatch.setattr(
        china_a_share.requests,
        "post",
        lambda *args, **kwargs: FakeResponse({"announcements": None}),
    )

    result = china_a_share.get_cninfo_announcements(
        "000997.SZ",
        "2026-05-16",
        "2026-06-15",
    )

    assert "No CNINFO announcements found for 000997.SZ between 2026-05-16 and 2026-06-15" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_renders_rows(monkeypatch):
    from tradingagents.dataflows import china_a_share

    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": {
                    "code": "000997",
                    "name": "新大陆",
                    "klines": [
                        "2026-06-14,100.0,10.0,-20.0,30.0,70.0",
                        "2026-06-15,10401498.0,4516720.0,-14918219.0,-1018470.0,11419968.0",
                    ],
                }
            }

    def fake_get(url, params=None, **kwargs):
        calls.append((url, params))
        return FakeResponse()

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ", limit=10)

    assert "## Eastmoney fund flow for 000997.SZ" in result
    assert "- Security code: 000997" in result
    assert "| 2026-06-15 | 10,401,498.00 | 4,516,720.00 | -14,918,219.00 | -1,018,470.00 | 11,419,968.00 |" in result
    fund_call = next((params for url, params in calls if "fflow/daykline" in url), {})
    assert fund_call["secid"] == "0.000997"
    assert fund_call["lmt"] == "0"


@pytest.mark.unit
def test_get_eastmoney_realtime_quote_renders_intraday_ohlcv(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": {
                    "f57": "000997",
                    "f43": 1821,
                    "f44": 1854,
                    "f45": 1796,
                    "f46": 1800,
                    "f47": 143146,
                    "f48": 262215704.01,
                    "f170": 207,
                }
            }

    monkeypatch.setattr(china_a_share.requests, "get", lambda *args, **kwargs: FakeResponse())

    result = china_a_share.get_eastmoney_realtime_quote("000997.SZ")

    assert "## Eastmoney realtime quote for 000997.SZ" in result
    assert "| Latest price | 18.21 |" in result
    assert "| Open | 18.00 |" in result
    assert "| High | 18.54 |" in result
    assert "| Low | 17.96 |" in result
    assert "| Volume | 143,146.00 |" in result
    assert "| Turnover amount | 262,215,704.01 |" in result
    assert "| Price change ratio | 2.07% |" in result


@pytest.mark.unit
def test_get_eastmoney_realtime_quote_falls_back_to_tencent(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, text="", payload=None, error=None):
            self.text = text
            self._payload = payload
            self._error = error
            self.encoding = "GBK"

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if "eastmoney" in url:
            return FakeResponse(error=RuntimeError("eastmoney quote unavailable"))
        fields = [""] * 38
        fields[0] = "51"
        fields[1] = "新大陆"
        fields[2] = "000997"
        fields[3] = "18.24"
        fields[4] = "17.84"
        fields[5] = "18.00"
        fields[30] = "20260615132954"
        fields[31] = "0.40"
        fields[32] = "2.24"
        fields[33] = "18.54"
        fields[34] = "17.96"
        fields[35] = "18.24/154994/283816994"
        fields[36] = "154994"
        fields[37] = "28382"
        return FakeResponse(f'v_sz000997="{"~".join(fields)}";')

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_realtime_quote("000997.SZ")

    assert "## Tencent realtime quote for 000997.SZ" in result
    assert "| Latest price | 18.24 |" in result
    assert "| Open | 18.00 |" in result
    assert "| High | 18.54 |" in result
    assert "| Low | 17.96 |" in result
    assert "| Volume (hands) | 154,994.00 |" in result
    assert "| Turnover amount | 283,816,994.00 |" in result
    assert "| Price change ratio | 2.24% |" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_tries_fallback_endpoint(monkeypatch):
    from tradingagents.dataflows import china_a_share

    urls = []

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            if self._payload is None:
                raise RuntimeError("primary failed")

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        urls.append(url)
        if len(urls) == 1:
            return FakeResponse(None)
        return FakeResponse(
            {
                "data": {
                    "code": "000997",
                    "name": "新大陆",
                    "klines": ["2026-06-15,10401498.0,4516720.0,-14918219.0,-1018470.0,11419968.0"],
                }
            }
        )

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ")

    assert urls[:2] == [
        "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
        "http://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
    ]
    assert "10,401,498.00" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_tries_daykline_page_endpoint(monkeypatch):
    from tradingagents.dataflows import china_a_share

    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": {
                    "code": "000997",
                    "klines": [
                        "2026-06-15,10300493.0,10367597.0,-20668090.0,-10345065.0,20645558.0",
                    ],
                }
            }

    def fake_get(url, params=None, **kwargs):
        calls.append((url, params))
        return FakeResponse()

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ")

    fund_call = next((params for url, params in calls if "fflow/daykline" in url), {})
    assert fund_call["ut"] == "b2884a393a59ad64002292a3e90d46a5"
    assert "| 2026-06-15 | 10,300,493.00 | 10,367,597.00 | -20,668,090.00 | -10,345,065.00 | 20,645,558.00 |" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_appends_realtime_snapshot(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if "fflow/daykline" in url:
            return FakeResponse(
                {
                    "data": {
                        "code": "000997",
                        "klines": [
                            "2026-06-12,7344385.0,-3026722.0,-4317662.0,-763651.0,8108036.0",
                        ],
                    }
                }
            )
        return FakeResponse(
            {
                "data": {
                    "f57": "000997",
                    "f43": 1822,
                    "f47": 170229,
                    "f48": 311558924,
                    "f62": 10300493,
                    "f184": 319,
                    "f66": 20645558,
                    "f69": 639,
                    "f72": -10345065,
                    "f75": -320,
                    "f78": -20668090,
                    "f81": -640,
                    "f84": 10367597,
                    "f87": 321,
                }
            }
        )

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ")

    assert "## Eastmoney fund flow for 000997.SZ" in result
    assert "## Eastmoney realtime fund-flow snapshot for 000997.SZ" in result
    assert "| Main net inflow | 10,300,493.00 | 3.19% |" in result
    assert "| Super-large net inflow | 20,645,558.00 | 6.39% |" in result
    assert "| Small-order net inflow | 10,367,597.00 | 3.21% |" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_prefers_h5_realtime_snapshot(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if "fflow/daykline" in url:
            return FakeResponse(
                {
                    "data": {
                        "code": "000997",
                        "klines": [
                            "2026-06-12,7344385.0,-3026722.0,-4317662.0,-763651.0,8108036.0",
                        ],
                    }
                }
            )
        if "getZJLXData" in url:
            return FakeResponse(
                {
                    "data": {
                        "f57": "000997",
                        "f135": 106306657,
                        "f136": 99132501,
                        "f137": 7174156,
                        "f138": 40149781,
                        "f139": 19504223,
                        "f140": 20645558,
                        "f141": 66156876,
                        "f142": 79628278,
                        "f143": -13471402,
                        "f144": 114832670,
                        "f145": 135908122,
                        "f146": -21075452,
                        "f147": 117469062,
                        "f148": 103567766,
                        "f149": 13901296,
                    }
                }
            )
        raise AssertionError("stock/get should not be used when H5 realtime data is valid")

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ")

    assert "- Source: Eastmoney H5 visible fund-flow endpoint." in result
    assert "| Main net inflow | 106,306,657.00 | 99,132,501.00 | 7,174,156.00 |" in result
    assert "| Super-large net inflow | 40,149,781.00 | 19,504,223.00 | 20,645,558.00 |" in result


@pytest.mark.unit
def test_parse_eastmoney_visible_fund_flow_snapshot_from_chrome_text():
    from tradingagents.dataflows import china_a_share

    visible_text = """
    实时资金流向图
    今日主力净流入： 1030.0493万 主力净比： 3.19%
    今日超大单净流入： 2064.5558万 超大单净比： 6.39%
    今日大单净流入： -1034.5065万 大单净比： -3.20%
    今日中单净流入： -2066.8090万 中单净比： -6.40%
    今日小单净流入： 1036.7597万 小单净比： 3.21%
    """

    result = china_a_share.parse_eastmoney_visible_fund_flow_snapshot(
        "000997.SZ",
        visible_text,
    )

    assert "## Eastmoney visible-page fund-flow snapshot for 000997.SZ" in result
    assert "| Main net inflow | 1030.0493万 | 3.19% |" in result
    assert "| Super-large net inflow | 2064.5558万 | 6.39% |" in result
    assert "| Large-order net inflow | -1034.5065万 | -3.20% |" in result
    assert "| Medium-order net inflow | -2066.8090万 | -6.40% |" in result
    assert "| Small-order net inflow | 1036.7597万 | 3.21% |" in result


@pytest.mark.unit
def test_get_eastmoney_fund_flow_falls_back_to_realtime_snapshot(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, error=None):
            self._payload = payload
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if "fflow/kline" in url:
            return FakeResponse(error=RuntimeError("kline unavailable"))
        return FakeResponse(
            {
                "data": {
                    "f57": "000997",
                    "f58": "新大陆",
                    "f43": 1821,
                    "f47": 143146,
                    "f48": 262215704.01,
                    "f62": 1,
                    "f184": 196,
                    "f66": 1881,
                    "f69": 245,
                    "f72": -3977,
                    "f75": -110,
                    "f78": 142,
                    "f81": 10,
                    "f84": -204,
                    "f87": -50,
                }
            }
        )

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    result = china_a_share.get_eastmoney_fund_flow("000997.SZ")

    assert "## Eastmoney realtime fund-flow snapshot for 000997.SZ" in result
    assert "- Security code: 000997" in result
    assert "| Latest price | 18.21 |" in result
    assert "| Turnover amount | 262,215,704.01 |" in result
    assert "| Main net inflow | 1.00 | 1.96% |" in result
    assert "| Super-large net inflow | 1,881.00 | 2.45% |" in result


@pytest.mark.unit
def test_list_china_a_share_stocks_resolves_exchange_suffixes(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if url.endswith("/sse_stock.json"):
            return FakeResponse({"stockList": [{"code": "600519", "zwjc": "Kweichow Moutai"}]})
        if url.endswith("/szse_stock.json"):
            return FakeResponse({"stockList": [{"code": "000001", "zwjc": "Ping An Bank"}]})
        raise AssertionError(url)

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    stocks = china_a_share.list_china_a_share_stocks()

    assert {"code": "600519", "ticker": "600519.SS", "market": "SS", "name": "Kweichow Moutai"} in stocks
    assert {"code": "000001", "ticker": "000001.SZ", "market": "SZ", "name": "Ping An Bank"} in stocks


@pytest.mark.unit
def test_list_china_a_share_stocks_falls_back_to_eastmoney_when_cninfo_fails(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, error=None):
            self._payload = payload
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    def fake_get(url, **kwargs):
        if "cninfo" in url:
            return FakeResponse(error=RuntimeError("cninfo unavailable"))
        if "clist/get" in url:
            return FakeResponse(
                {
                    "data": {
                        "diff": [
                            {"f12": "000001", "f13": 0, "f14": "Ping An Bank"},
                            {"f12": "600519", "f13": 1, "f14": "Kweichow Moutai"},
                        ]
                    }
                }
            )
        raise AssertionError(url)

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    stocks = china_a_share.list_china_a_share_stocks()

    assert stocks == [
        {"code": "000001", "ticker": "000001.SZ", "market": "SZ", "name": "Ping An Bank"},
        {"code": "600519", "ticker": "600519.SS", "market": "SS", "name": "Kweichow Moutai"},
    ]


@pytest.mark.unit
def test_list_china_a_share_stocks_reads_all_eastmoney_pages(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, error=None):
            self._payload = payload
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    pages = []

    def fake_get(url, params=None, **kwargs):
        if "cninfo" in url:
            return FakeResponse(error=RuntimeError("cninfo unavailable"))
        if "clist/get" in url:
            page = int(params["pn"])
            pages.append(page)
            if page == 1:
                return FakeResponse(
                    {
                        "data": {
                            "total": 3,
                            "diff": [
                                {"f12": "000001", "f13": 0, "f14": "Ping An Bank"},
                                {"f12": "600519", "f13": 1, "f14": "Kweichow Moutai"},
                            ],
                        }
                    }
                )
            if page == 2:
                return FakeResponse(
                    {
                        "data": {
                            "total": 3,
                            "diff": [
                                {"f12": "688981", "f13": 1, "f14": "SMIC"},
                            ],
                        }
                    }
                )
        raise AssertionError((url, params))

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    stocks = china_a_share.list_china_a_share_stocks()

    assert pages == [1, 2]
    assert [stock["ticker"] for stock in stocks] == ["000001.SZ", "600519.SS", "688981.SS"]


@pytest.mark.unit
def test_list_china_a_share_stocks_retries_each_eastmoney_page_on_next_mirror(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, error=None):
            self._payload = payload
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    calls = []

    def fake_get(url, params=None, **kwargs):
        if "cninfo" in url:
            return FakeResponse(error=RuntimeError("cninfo unavailable"))
        page = int(params["pn"])
        calls.append((url.startswith("https://"), page))
        if page == 1:
            return FakeResponse(
                {
                    "data": {
                        "total": 3,
                        "diff": [
                            {"f12": "000001", "f13": 0, "f14": "Ping An Bank"},
                            {"f12": "600519", "f13": 1, "f14": "Kweichow Moutai"},
                        ],
                    }
                }
            )
        if page == 2 and url.startswith("https://"):
            return FakeResponse(error=RuntimeError("temporary page failure"))
        if page == 2:
            return FakeResponse(
                {
                    "data": {
                        "total": 3,
                        "diff": [{"f12": "688981", "f13": 1, "f14": "SMIC"}],
                    }
                }
            )
        raise AssertionError((url, params))

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    stocks = china_a_share.list_china_a_share_stocks()

    assert calls == [(True, 1), (True, 2), (False, 2)]
    assert [stock["ticker"] for stock in stocks] == ["000001.SZ", "600519.SS", "688981.SS"]


@pytest.mark.unit
def test_list_china_a_share_stocks_retries_transient_eastmoney_page_failures(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, error=None):
            self._payload = payload
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    attempts = []

    def fake_get(url, params=None, **kwargs):
        if "cninfo" in url:
            return FakeResponse(error=RuntimeError("cninfo unavailable"))
        attempts.append(url.startswith("https://"))
        if len(attempts) <= 2:
            return FakeResponse(error=RuntimeError("temporary stock-list failure"))
        return FakeResponse(
            {
                "data": {
                    "total": 1,
                    "diff": [{"f12": "000001", "f13": 0, "f14": "Ping An Bank"}],
                }
            }
        )

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)
    monkeypatch.setattr(china_a_share.time, "sleep", lambda _seconds: None)

    stocks = china_a_share.list_china_a_share_stocks()

    assert attempts == [True, False, True]
    assert stocks == [{"code": "000001", "ticker": "000001.SZ", "market": "SZ", "name": "Ping An Bank"}]


@pytest.mark.unit
def test_list_china_a_share_stocks_falls_back_to_sina_when_primary_sources_fail(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, payload=None, text="", error=None):
            self._payload = payload
            self.text = text
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return self._payload

    def fake_get(url, params=None, **kwargs):
        if "cninfo" in url or "clist/get" in url:
            return FakeResponse(error=RuntimeError("source unavailable"))
        if "getHQNodeStockCount" in url:
            return FakeResponse(text='"4"')
        if "getHQNodeData" in url:
            return FakeResponse(
                text=(
                    "["
                    '{"symbol":"sz000001","code":"000001","name":"Ping An Bank"},'
                    '{"symbol":"sh600519","code":"600519","name":"Kweichow Moutai"},'
                    '{"symbol":"sh688981","code":"688981","name":"SMIC"},'
                    '{"symbol":"bj920000","code":"920000","name":"Unsupported BJ"}'
                    "]"
                )
            )
        raise AssertionError((url, params))

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    stocks = china_a_share.list_china_a_share_stocks()

    assert stocks == [
        {"code": "000001", "ticker": "000001.SZ", "market": "SZ", "name": "Ping An Bank"},
        {"code": "600519", "ticker": "600519.SS", "market": "SS", "name": "Kweichow Moutai"},
        {"code": "688981", "ticker": "688981.SS", "market": "SS", "name": "SMIC"},
    ]


@pytest.mark.unit
def test_list_china_a_share_stocks_reads_all_sina_pages(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, text="", error=None):
            self.text = text
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

    pages = []

    def fake_get(url, params=None, **kwargs):
        if "cninfo" in url or "clist/get" in url:
            return FakeResponse(error=RuntimeError("source unavailable"))
        if "getHQNodeStockCount" in url:
            return FakeResponse(text='"3"')
        if "getHQNodeData" in url:
            page = int(params["page"])
            pages.append(page)
            if page == 1:
                return FakeResponse(
                    text=(
                        "["
                        '{"symbol":"sz000001","code":"000001","name":"Ping An Bank"},'
                        '{"symbol":"sh600519","code":"600519","name":"Kweichow Moutai"}'
                        "]"
                    )
                )
            if page == 2:
                return FakeResponse(text='[{"symbol":"sh688981","code":"688981","name":"SMIC"}]')
        raise AssertionError((url, params))

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)
    monkeypatch.setattr(china_a_share, "SINA_STOCK_PAGE_SIZE", 2)

    stocks = china_a_share.list_china_a_share_stocks()

    assert pages == [1, 2]
    assert [stock["ticker"] for stock in stocks] == ["000001.SZ", "600519.SS", "688981.SS"]


@pytest.mark.unit
def test_get_china_a_share_daily_ohlcv_parses_rows(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": {
                    "klines": [
                        "2026-06-14,10.00,10.10,10.20,9.90,1000,10000.0",
                        "2026-06-15,10.10,10.20,10.30,10.00,1200,12200.0",
                    ]
                }
            }

    calls = {}

    def fake_get(url, params=None, **kwargs):
        calls["url"] = url
        calls["params"] = params
        return FakeResponse()

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    rows = china_a_share.get_china_a_share_daily_ohlcv("000001.SZ", "2026-06-16", rows=2)

    assert calls["params"]["secid"] == "0.000001"
    assert calls["params"]["lmt"] == "2"
    assert rows == [
        {
            "date": "2026-06-14",
            "open": 10.0,
            "close": 10.1,
            "high": 10.2,
            "low": 9.9,
            "volume": 1000.0,
            "amount": 10000.0,
        },
        {
            "date": "2026-06-15",
            "open": 10.1,
            "close": 10.2,
            "high": 10.3,
            "low": 10.0,
            "volume": 1200.0,
            "amount": 12200.0,
        },
    ]


@pytest.mark.unit
def test_get_china_a_share_daily_ohlcv_falls_back_to_sina(monkeypatch):
    from tradingagents.dataflows import china_a_share

    class FakeResponse:
        def __init__(self, text="", error=None):
            self.text = text
            self._error = error

        def raise_for_status(self):
            if self._error:
                raise self._error

        def json(self):
            return {}

    calls = []

    def fake_get(url, params=None, **kwargs):
        calls.append((url, params))
        if "eastmoney" in url:
            return FakeResponse(error=RuntimeError("eastmoney daily kline unavailable"))
        if "getKLineData" in url:
            return FakeResponse(
                text=(
                    "/*<script>location.href='//sina.com';</script>*/\n"
                    "var KLC_ML_sz000001=(["
                    '{"day":"2026-06-13","open":"10.000","high":"10.300","low":"9.900","close":"10.100","volume":"1000"},'
                    '{"day":"2026-06-16","open":"10.100","high":"10.400","low":"10.000","close":"10.200","volume":"1200"}'
                    "]);"
                )
            )
        raise AssertionError((url, params))

    monkeypatch.setattr(china_a_share.requests, "get", fake_get)

    rows = china_a_share.get_china_a_share_daily_ohlcv("000001.SZ", "2026-06-16", rows=2)

    sina_call = next(params for url, params in calls if "getKLineData" in url)
    assert sina_call["symbol"] == "sz000001"
    assert sina_call["datalen"] == "2"
    assert rows == [
        {
            "date": "2026-06-13",
            "open": 10.0,
            "close": 10.1,
            "high": 10.3,
            "low": 9.9,
            "volume": 1000.0,
            "amount": 0.0,
        },
        {
            "date": "2026-06-16",
            "open": 10.1,
            "close": 10.2,
            "high": 10.4,
            "low": 10.0,
            "volume": 1200.0,
            "amount": 0.0,
        },
    ]
