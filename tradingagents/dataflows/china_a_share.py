"""China A-share announcement and fund-flow helpers."""

from __future__ import annotations

from datetime import datetime
import json
import re
import time
from typing import Any

import requests

CNINFO_BASE_URL = "http://www.cninfo.com.cn"
CNINFO_STATIC_BASE_URL = "http://static.cninfo.com.cn"
CNINFO_TIMEOUT_SECONDS = 15
EASTMONEY_TIMEOUT_SECONDS = 15
EASTMONEY_FUND_FLOW_URLS = (
    "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
    "http://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
    "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get",
    "https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get",
    "http://push2.eastmoney.com/api/qt/stock/fflow/kline/get",
    "http://push2his.eastmoney.com/api/qt/stock/fflow/kline/get",
)
EASTMONEY_DAILY_KLINE_URLS = (
    "https://push2his.eastmoney.com/api/qt/stock/kline/get",
    "http://push2his.eastmoney.com/api/qt/stock/kline/get",
)
SINA_DAILY_KLINE_URLS = (
    "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20KLC_ML_{symbol}=/CN_MarketDataService.getKLineData",
    "http://quotes.sina.cn/cn/api/jsonp_v2.php/var%20KLC_ML_{symbol}=/CN_MarketDataService.getKLineData",
)
EASTMONEY_STOCK_LIST_URLS = (
    "https://push2.eastmoney.com/api/qt/clist/get",
    "http://push2.eastmoney.com/api/qt/clist/get",
)
EASTMONEY_STOCK_LIST_RETRIES = 3
SINA_STOCK_COUNT_URL = (
    "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    "Market_Center.getHQNodeStockCount"
)
SINA_STOCK_PAGE_URL = (
    "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    "Market_Center.getHQNodeData"
)
SINA_STOCK_PAGE_SIZE = 100
SHANGHAI_A_SHARE_PREFIXES = ("600", "601", "603", "605", "688")
SHENZHEN_A_SHARE_PREFIXES = ("000", "001", "002", "003", "300", "301")
EASTMONEY_FUND_FLOW_PAGE_URL = "https://data.eastmoney.com/zjlx/{code}.html"
EASTMONEY_H5_REALTIME_FUND_URL = "https://emdatah5.eastmoney.com/dc/ZJLX/getZJLXData"
EASTMONEY_REALTIME_URLS = (
    "https://push2.eastmoney.com/api/qt/stock/get",
    "http://push2.eastmoney.com/api/qt/stock/get",
    "https://push2his.eastmoney.com/api/qt/stock/get",
    "http://push2his.eastmoney.com/api/qt/stock/get",
)
TENCENT_REALTIME_URLS = (
    "https://qt.gtimg.cn/q={symbol}",
    "http://qt.gtimg.cn/q={symbol}",
)


def _plain_a_share_code(ticker: str) -> str:
    code = ticker.strip().upper().split(".")[0]
    if not (len(code) == 6 and code.isdigit()):
        raise ValueError(f"Unsupported China A-share ticker: {ticker}")
    return code


def _is_shanghai(ticker: str) -> bool:
    ticker_upper = ticker.strip().upper()
    code = _plain_a_share_code(ticker_upper)
    return ticker_upper.endswith(".SS") or code.startswith(("6", "9"))


def _cninfo_market(ticker: str) -> str:
    return "sse" if _is_shanghai(ticker) else "szse"


def _eastmoney_secid(ticker: str) -> str:
    market = "1" if _is_shanghai(ticker) else "0"
    return f"{market}.{_plain_a_share_code(ticker)}"


def _headers() -> dict[str, str]:
    return {
        "User-Agent": "Mozilla/5.0",
        "Referer": f"{CNINFO_BASE_URL}/",
        "X-Requested-With": "XMLHttpRequest",
    }


def _cninfo_stock_index_url(market: str) -> str:
    return f"{CNINFO_BASE_URL}/new/data/{market}_stock.json"


def _cninfo_org_id(ticker: str) -> str:
    code = _plain_a_share_code(ticker)
    market = _cninfo_market(ticker)
    response = requests.get(
        _cninfo_stock_index_url(market),
        headers=_headers(),
        timeout=CNINFO_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    stock_list = response.json().get("stockList") or []
    for item in stock_list:
        if str(item.get("code")) == code:
            org_id = str(item.get("orgId") or "").strip()
            if org_id:
                return org_id
    raise ValueError(f"CNINFO orgId not found for {ticker}")


def _format_cninfo_time(value: Any) -> str:
    if value in (None, ""):
        return "N/A"
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000).strftime("%Y-%m-%d")
    return str(value)


def _cninfo_url(path: str | None) -> str:
    if not path:
        return ""
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return f"{CNINFO_STATIC_BASE_URL}/{path.lstrip('/')}"


def get_cninfo_announcements(
    ticker: str,
    start_date: str,
    end_date: str,
    limit: int = 10,
) -> str:
    """Return recent official CNINFO announcements for an A-share ticker."""
    code = _plain_a_share_code(ticker)
    market = _cninfo_market(ticker)
    org_id = _cninfo_org_id(ticker)
    page_size = max(1, min(int(limit), 30))
    response = requests.post(
        f"{CNINFO_BASE_URL}/new/hisAnnouncement/query",
        data={
            "stock": f"{code},{org_id}",
            "searchkey": "",
            "plate": market,
            "category": "",
            "trade": "",
            "column": market,
            "pageNum": "1",
            "pageSize": str(page_size),
            "seDate": f"{start_date}~{end_date}",
            "sortName": "",
            "sortType": "",
            "isHLtitle": "true",
        },
        headers=_headers(),
        timeout=CNINFO_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    announcements = payload.get("announcements") or []
    if not announcements:
        return f"No CNINFO announcements found for {ticker} between {start_date} and {end_date}"

    lines = [
        f"## CNINFO official announcements for {ticker}",
        "",
        "| Date | Security | Title | Link |",
        "|---|---|---|---|",
    ]
    for item in announcements[:page_size]:
        title = str(item.get("announcementTitle") or "").replace("\n", " ").strip()
        security = str(item.get("secName") or code).strip()
        date = _format_cninfo_time(item.get("announcementTime"))
        link = _cninfo_url(item.get("adjunctUrl"))
        lines.append(f"| {date} | {security} | {title or 'N/A'} | {link} |")
    return "\n".join(lines)


def _format_money(value: str) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def list_china_a_share_stocks() -> list[dict[str, str]]:
    """Return Shanghai and Shenzhen A-share metadata from public stock lists."""
    errors: list[tuple[str, Exception]] = []
    try:
        return _list_cninfo_a_share_stocks()
    except Exception as exc:  # noqa: BLE001 - public stock-pool sources can fail independently
        errors.append(("CNINFO", exc))
    try:
        return _list_eastmoney_a_share_stocks()
    except Exception as exc:  # noqa: BLE001 - try the next public stock-list source
        errors.append(("Eastmoney", exc))
    try:
        return _list_sina_a_share_stocks()
    except Exception as exc:  # noqa: BLE001 - preserve all source failures
        errors.append(("Sina", exc))
    detail = "; ".join(f"{name}: {error}" for name, error in errors)
    raise RuntimeError(f"Unable to fetch China A-share stock list from public sources: {detail}")


def _list_cninfo_a_share_stocks() -> list[dict[str, str]]:
    stocks: list[dict[str, str]] = []
    for market_key, suffix, market_label in (
        ("sse", ".SS", "SS"),
        ("szse", ".SZ", "SZ"),
    ):
        response = requests.get(
            _cninfo_stock_index_url(market_key),
            headers=_headers(),
            timeout=CNINFO_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        for item in response.json().get("stockList") or []:
            code = str(item.get("code") or "").strip()
            if len(code) != 6 or not code.isdigit():
                continue
            name = str(item.get("zwjc") or item.get("secName") or code).strip()
            stocks.append(
                {
                    "code": code,
                    "ticker": f"{code}{suffix}",
                    "market": market_label,
                    "name": name or code,
                }
            )
    return stocks


def _list_eastmoney_a_share_stocks() -> list[dict[str, str]]:
    page_size = 100
    base_params = {
        "pn": "1",
        "pz": str(page_size),
        "po": "1",
        "np": "1",
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
        "fltt": "2",
        "invt": "2",
        "fid": "f3",
        "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
        "fields": "f12,f13,f14",
    }
    stocks: list[dict[str, str]] = []
    page = 1
    total: int | None = None
    while total is None or len(stocks) < total:
        data = _fetch_eastmoney_stock_list_page(base_params, page)
        rows = data.get("diff") or []
        if total is None:
            try:
                total = int(data.get("total") or 0)
            except (TypeError, ValueError):
                total = 0
        if not rows:
            break
        for item in rows:
            code = str(item.get("f12") or "").strip()
            if len(code) != 6 or not code.isdigit():
                continue
            market_id = str(item.get("f13"))
            if market_id == "1":
                suffix, market_label = ".SS", "SS"
            elif market_id == "0":
                suffix, market_label = ".SZ", "SZ"
            else:
                continue
            name = str(item.get("f14") or code).strip()
            stocks.append(
                {
                    "code": code,
                    "ticker": f"{code}{suffix}",
                    "market": market_label,
                    "name": name or code,
                }
            )
        if total <= 0:
            break
        page += 1
    return stocks


def _fetch_eastmoney_stock_list_page(base_params: dict[str, str], page: int) -> dict[str, Any]:
    params = dict(base_params)
    params["pn"] = str(page)
    last_error: Exception | None = None
    for attempt in range(EASTMONEY_STOCK_LIST_RETRIES):
        for url in EASTMONEY_STOCK_LIST_URLS:
            try:
                response = requests.get(
                    url,
                    params=params,
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=EASTMONEY_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                return response.json().get("data") or {}
            except Exception as exc:  # noqa: BLE001 - try the next public mirror
                last_error = exc
        if attempt < EASTMONEY_STOCK_LIST_RETRIES - 1:
            time.sleep(0.5)
    raise RuntimeError(f"Eastmoney stock-list page {page} request failed: {last_error}")


def _sina_json_payload(response: Any) -> Any:
    text = str(getattr(response, "text", "") or "").strip()
    if not text:
        try:
            return response.json()
        except AttributeError:
            return None
    return json.loads(text)


def _sina_supported_market(code: str, symbol: str) -> tuple[str, str] | None:
    symbol_lower = symbol.strip().lower()
    if symbol_lower.startswith("bj"):
        return None
    if code.startswith(SHANGHAI_A_SHARE_PREFIXES):
        return ".SS", "SS"
    if code.startswith(SHENZHEN_A_SHARE_PREFIXES):
        return ".SZ", "SZ"
    return None


def _list_sina_a_share_stocks() -> list[dict[str, str]]:
    count_response = requests.get(
        SINA_STOCK_COUNT_URL,
        params={"node": "hs_a"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=EASTMONEY_TIMEOUT_SECONDS,
    )
    count_response.raise_for_status()
    total = int(_sina_json_payload(count_response) or 0)
    page_size = max(1, int(SINA_STOCK_PAGE_SIZE))
    total_pages = max(1, (total + page_size - 1) // page_size)

    stocks: list[dict[str, str]] = []
    for page in range(1, total_pages + 1):
        page_response = requests.get(
            SINA_STOCK_PAGE_URL,
            params={
                "page": str(page),
                "num": str(page_size),
                "sort": "symbol",
                "asc": "1",
                "node": "hs_a",
                "_s_r_a": "page",
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=EASTMONEY_TIMEOUT_SECONDS,
        )
        page_response.raise_for_status()
        rows = _sina_json_payload(page_response) or []
        if not rows:
            break
        for item in rows:
            code = str(item.get("code") or "").strip()
            if len(code) != 6 or not code.isdigit():
                continue
            symbol = str(item.get("symbol") or "").strip()
            market = _sina_supported_market(code, symbol)
            if market is None:
                continue
            suffix, market_label = market
            name = str(item.get("name") or code).strip()
            stocks.append(
                {
                    "code": code,
                    "ticker": f"{code}{suffix}",
                    "market": market_label,
                    "name": name or code,
                }
            )
    return stocks


def _parse_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_china_a_share_daily_ohlcv(
    ticker: str,
    end_date: str,
    rows: int,
) -> list[dict[str, float | str]]:
    """Return recent daily OHLCV rows for an A-share ticker from public K-line APIs."""
    row_limit = max(1, int(rows))
    params = {
        "secid": _eastmoney_secid(ticker),
        "klt": "101",
        "fqt": "1",
        "lmt": str(row_limit),
        "end": end_date.replace("-", ""),
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57",
        "ut": "b2884a393a59ad64002292a3e90d46a5",
    }
    last_error: Exception | None = None
    data: dict[str, Any] = {}
    for url in EASTMONEY_DAILY_KLINE_URLS:
        try:
            response = requests.get(
                url,
                params=params,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json().get("data") or {}
            break
        except Exception as exc:  # noqa: BLE001 - try next public mirror
            last_error = exc
    else:
        return _get_sina_daily_ohlcv(ticker, end_date, row_limit, last_error)

    parsed_rows: list[dict[str, float | str]] = []
    for raw_row in data.get("klines") or []:
        parts = str(raw_row).split(",")
        if len(parts) < 7:
            continue
        date, open_, close, high, low, volume, amount = parts[:7]
        open_value = _parse_float(open_)
        close_value = _parse_float(close)
        high_value = _parse_float(high)
        low_value = _parse_float(low)
        volume_value = _parse_float(volume)
        amount_value = _parse_float(amount)
        if None in (open_value, close_value, high_value, low_value):
            continue
        parsed_rows.append(
            {
                "date": date,
                "open": open_value,
                "close": close_value,
                "high": high_value,
                "low": low_value,
                "volume": volume_value or 0.0,
                "amount": amount_value or 0.0,
            }
        )
    parsed_rows.sort(key=lambda row: str(row["date"]))
    if not parsed_rows:
        return _get_sina_daily_ohlcv(ticker, end_date, row_limit, last_error)
    return parsed_rows


def _parse_sina_daily_kline_text(text: str) -> list[dict[str, Any]]:
    match = re.search(r"=\((\[.*\])\);?", text, flags=re.S)
    if not match:
        raise ValueError("Sina daily K-line response has no JSONP payload")
    payload = json.loads(match.group(1))
    if not isinstance(payload, list):
        raise ValueError("Sina daily K-line payload is not a list")
    return payload


def _get_sina_daily_ohlcv(
    ticker: str,
    end_date: str,
    rows: int,
    previous_error: Exception | None,
) -> list[dict[str, float | str]]:
    symbol = _sina_symbol(ticker)
    row_limit = max(1, int(rows))
    last_error = previous_error
    for url_template in SINA_DAILY_KLINE_URLS:
        try:
            response = requests.get(
                url_template.format(symbol=symbol),
                params={
                    "symbol": symbol,
                    "scale": "240",
                    "ma": "no",
                    "datalen": str(row_limit),
                },
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            parsed_rows: list[dict[str, float | str]] = []
            for item in _parse_sina_daily_kline_text(response.text):
                date = str(item.get("day") or "").strip()
                if not date or date > end_date:
                    continue
                open_value = _parse_float(item.get("open"))
                close_value = _parse_float(item.get("close"))
                high_value = _parse_float(item.get("high"))
                low_value = _parse_float(item.get("low"))
                volume_value = _parse_float(item.get("volume"))
                if None in (open_value, close_value, high_value, low_value):
                    continue
                parsed_rows.append(
                    {
                        "date": date,
                        "open": open_value,
                        "close": close_value,
                        "high": high_value,
                        "low": low_value,
                        "volume": volume_value or 0.0,
                        "amount": 0.0,
                    }
                )
            parsed_rows.sort(key=lambda row: str(row["date"]))
            if parsed_rows:
                return parsed_rows[-row_limit:]
            last_error = ValueError("Sina daily K-line response has no usable rows")
        except Exception as exc:  # noqa: BLE001 - try the next public mirror
            last_error = exc
    raise RuntimeError(f"Sina daily K-line request failed after Eastmoney failure: {previous_error}; {last_error}")


def _format_scaled_price(value: Any) -> str:
    try:
        return f"{float(value) / 100:.2f}"
    except (TypeError, ValueError):
        return str(value)


def _eastmoney_h5_realtime_fund_snapshot(ticker: str) -> str:
    response = requests.get(
        EASTMONEY_H5_REALTIME_FUND_URL,
        params={
            "secid": _eastmoney_secid(ticker),
            "fields": (
                "f57,f58,f135,f136,f137,f138,f139,f140,f141,f142,f143,"
                "f144,f145,f146,f147,f148,f149,f86"
            ),
            "ut": "b2884a393a59ad64002292a3e90d46a5",
        },
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": EASTMONEY_FUND_FLOW_PAGE_URL.format(code=_plain_a_share_code(ticker)),
        },
        timeout=EASTMONEY_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json().get("data") or {}
    if not any(data.get(field) not in (None, "", "-") for field in ("f137", "f140", "f143", "f146", "f149")):
        raise ValueError("Eastmoney H5 realtime fund-flow response has no net-flow fields")

    rows = (
        ("Main net inflow", "f135", "f136", "f137"),
        ("Super-large net inflow", "f138", "f139", "f140"),
        ("Large-order net inflow", "f141", "f142", "f143"),
        ("Medium-order net inflow", "f144", "f145", "f146"),
        ("Small-order net inflow", "f147", "f148", "f149"),
    )
    lines = [
        f"## Eastmoney realtime fund-flow snapshot for {ticker}",
        "",
        f"- Security code: {data.get('f57') or _plain_a_share_code(ticker)}",
        "- Source: Eastmoney H5 visible fund-flow endpoint.",
        "- Unit: yuan; positive net values indicate net inflow.",
        "",
        "| Fund-flow field | Inflow | Outflow | Net inflow |",
        "|---|---:|---:|---:|",
    ]
    for label, inflow_field, outflow_field, net_field in rows:
        lines.append(
            f"| {label} | {_format_money(data.get(inflow_field))} | "
            f"{_format_money(data.get(outflow_field))} | {_format_money(data.get(net_field))} |"
        )
    return "\n".join(lines)


def _eastmoney_stock_get_fund_snapshot(ticker: str, previous_error: Exception | None) -> str:
    params = {
        "secid": _eastmoney_secid(ticker),
        "fields": "f43,f47,f48,f57,f58,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87",
    }
    last_error = previous_error
    data: dict[str, Any] = {}
    for url in EASTMONEY_REALTIME_URLS:
        try:
            response = requests.get(
                url,
                params=params,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json().get("data") or {}
            break
        except Exception as exc:  # noqa: BLE001 - try the next public mirror
            last_error = exc
    else:
        raise RuntimeError(f"Eastmoney fund-flow request failed: {last_error}")

    lines = [
        f"## Eastmoney realtime fund-flow snapshot for {ticker}",
        "",
        f"- Security code: {data.get('f57') or _plain_a_share_code(ticker)}",
        "- Unit: yuan unless otherwise noted; positive values indicate net inflow.",
        "- Realtime fields mirror the visible Eastmoney fund-flow page where available.",
        "",
        "| Field | Value |",
        "|---|---:|",
        f"| Latest price | {_format_scaled_price(data.get('f43'))} |",
        f"| Volume | {_format_money(data.get('f47'))} |",
        f"| Turnover amount | {_format_money(data.get('f48'))} |",
        "",
        "| Fund-flow field | Net inflow | Net ratio |",
        "|---|---:|---:|",
        f"| Main net inflow | {_format_money(data.get('f62'))} | {_format_scaled_price(data.get('f184'))}% |",
        f"| Super-large net inflow | {_format_money(data.get('f66'))} | {_format_scaled_price(data.get('f69'))}% |",
        f"| Large-order net inflow | {_format_money(data.get('f72'))} | {_format_scaled_price(data.get('f75'))}% |",
        f"| Medium-order net inflow | {_format_money(data.get('f78'))} | {_format_scaled_price(data.get('f81'))}% |",
        f"| Small-order net inflow | {_format_money(data.get('f84'))} | {_format_scaled_price(data.get('f87'))}% |",
    ]
    return "\n".join(lines)


def _eastmoney_realtime_fund_snapshot(ticker: str, previous_error: Exception | None) -> str:
    try:
        return _eastmoney_h5_realtime_fund_snapshot(ticker)
    except Exception as h5_error:  # noqa: BLE001 - fall back to quote API mirrors
        if previous_error is not None:
            h5_error = RuntimeError(f"{previous_error}; H5 realtime failed: {h5_error}")
        return _eastmoney_stock_get_fund_snapshot(ticker, h5_error)


_VISIBLE_FUND_FLOW_FIELDS = (
    ("主力", "Main net inflow"),
    ("超大单", "Super-large net inflow"),
    ("大单", "Large-order net inflow"),
    ("中单", "Medium-order net inflow"),
    ("小单", "Small-order net inflow"),
)


def parse_eastmoney_visible_fund_flow_snapshot(ticker: str, visible_text: str) -> str:
    """Parse Eastmoney fund-flow values from Chrome-rendered visible page text."""
    rows: list[tuple[str, str, str]] = []
    for cn_label, en_label in _VISIBLE_FUND_FLOW_FIELDS:
        pattern = (
            rf"今日{re.escape(cn_label)}净流入[：:]\s*"
            rf"([+\-−]?\d+(?:\.\d+)?(?:万|亿)?|--)\s+"
            rf"{re.escape(cn_label)}净比[：:]\s*"
            rf"([+\-−]?\d+(?:\.\d+)?%?|--)"
        )
        match = re.search(pattern, visible_text)
        if match:
            rows.append((en_label, match.group(1), match.group(2)))

    if not rows:
        raise ValueError("No Eastmoney visible fund-flow values found")

    lines = [
        f"## Eastmoney visible-page fund-flow snapshot for {ticker}",
        "",
        f"- Security code: {_plain_a_share_code(ticker)}",
        "- Source: Chrome-rendered Eastmoney fund-flow page text.",
        "- Positive values indicate net inflow.",
        "",
        "| Field | Net inflow | Net ratio |",
        "|---|---:|---:|",
    ]
    for label, inflow, ratio in rows:
        lines.append(f"| {label} | {inflow} | {ratio} |")
    return "\n".join(lines)


def _eastmoney_webpage_fund_snapshot(ticker: str, previous_error: Exception | None) -> str:
    code = _plain_a_share_code(ticker)
    try:
        response = requests.get(
            EASTMONEY_FUND_FLOW_PAGE_URL.format(code=code),
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://data.eastmoney.com/zjlx/",
            },
            timeout=EASTMONEY_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return parse_eastmoney_visible_fund_flow_snapshot(ticker, response.text)
    except Exception as exc:  # noqa: BLE001 - preserve the original API failure context
        raise RuntimeError(
            "Eastmoney visible-page fund-flow fallback failed after API failure: "
            f"{previous_error}; page error: {exc}"
        ) from exc


def _fetch_eastmoney_realtime(ticker: str, fields: str) -> dict[str, Any]:
    params = {
        "secid": _eastmoney_secid(ticker),
        "fields": fields,
    }
    last_error: Exception | None = None
    for url in EASTMONEY_REALTIME_URLS:
        try:
            response = requests.get(
                url,
                params=params,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return response.json().get("data") or {}
        except Exception as exc:  # noqa: BLE001 - try the next public mirror
            last_error = exc
    raise RuntimeError(f"Eastmoney realtime quote request failed: {last_error}")


def _tencent_symbol(ticker: str) -> str:
    market = "sh" if _is_shanghai(ticker) else "sz"
    return f"{market}{_plain_a_share_code(ticker)}"


def _sina_symbol(ticker: str) -> str:
    return _tencent_symbol(ticker)


def _fetch_tencent_quote(ticker: str) -> list[str]:
    symbol = _tencent_symbol(ticker)
    last_error: Exception | None = None
    for url_template in TENCENT_REALTIME_URLS:
        try:
            response = requests.get(
                url_template.format(symbol=symbol),
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            text = response.text
            if '="' in text:
                text = text.split('="', 1)[1]
            text = text.strip().strip('";')
            fields = text.split("~")
            if len(fields) > 35:
                return fields
        except Exception as exc:  # noqa: BLE001 - try the next public mirror
            last_error = exc
    raise RuntimeError(f"Tencent realtime quote request failed: {last_error}")


def _field_at(fields: list[str], index: int) -> str:
    return fields[index] if len(fields) > index else ""


def _format_tencent_quote(ticker: str, fields: list[str]) -> str:
    amount = ""
    trade_blob = _field_at(fields, 35)
    if trade_blob:
        parts = trade_blob.split("/")
        if len(parts) >= 3:
            amount = parts[2]
    lines = [
        f"## Tencent realtime quote for {ticker}",
        "",
        f"- Security code: {_field_at(fields, 2) or _plain_a_share_code(ticker)}",
        "- Latest price/open/high/low are realtime quote fields.",
        "",
        "| Field | Value |",
        "|---|---:|",
        f"| Latest price | {_field_at(fields, 3)} |",
        f"| Open | {_field_at(fields, 5)} |",
        f"| High | {_field_at(fields, 33)} |",
        f"| Low | {_field_at(fields, 34)} |",
        f"| Volume (hands) | {_format_money(_field_at(fields, 36))} |",
        f"| Turnover amount | {_format_money(amount)} |",
        f"| Price change ratio | {_field_at(fields, 32)}% |",
    ]
    return "\n".join(lines)


def get_eastmoney_realtime_quote(ticker: str) -> str:
    """Return Eastmoney realtime quote fields that approximate the current daily bar."""
    try:
        data = _fetch_eastmoney_realtime(
            ticker,
            "f43,f44,f45,f46,f47,f48,f57,f170",
        )
    except Exception:
        return _format_tencent_quote(ticker, _fetch_tencent_quote(ticker))

    lines = [
        f"## Eastmoney realtime quote for {ticker}",
        "",
        f"- Security code: {data.get('f57') or _plain_a_share_code(ticker)}",
        "- Latest price/open/high/low are scaled price fields from Eastmoney.",
        "",
        "| Field | Value |",
        "|---|---:|",
        f"| Latest price | {_format_scaled_price(data.get('f43'))} |",
        f"| Open | {_format_scaled_price(data.get('f46'))} |",
        f"| High | {_format_scaled_price(data.get('f44'))} |",
        f"| Low | {_format_scaled_price(data.get('f45'))} |",
        f"| Volume | {_format_money(data.get('f47'))} |",
        f"| Turnover amount | {_format_money(data.get('f48'))} |",
        f"| Price change ratio | {_format_scaled_price(data.get('f170'))}% |",
    ]
    return "\n".join(lines)


def get_eastmoney_fund_flow(ticker: str, limit: int = 10) -> str:
    """Return Eastmoney per-stock fund-flow rows for an A-share ticker."""
    row_limit = max(1, min(int(limit), 30))
    params = {
        "lmt": "0",
        "klt": "101",
        "secid": _eastmoney_secid(ticker),
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56",
        "ut": "b2884a393a59ad64002292a3e90d46a5",
    }
    last_error: Exception | None = None
    data: dict[str, Any] = {}
    for url in EASTMONEY_FUND_FLOW_URLS:
        try:
            response = requests.get(
                url,
                params=params,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=EASTMONEY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json().get("data") or {}
            break
        except Exception as exc:  # noqa: BLE001 - try the next public mirror
            last_error = exc
    else:
        try:
            return _eastmoney_webpage_fund_snapshot(ticker, last_error)
        except RuntimeError:
            pass
        return _eastmoney_realtime_fund_snapshot(ticker, last_error)

    rows = data.get("klines") or []
    code = str(data.get("code") or _plain_a_share_code(ticker))
    if not rows:
        try:
            return _eastmoney_webpage_fund_snapshot(ticker, last_error)
        except RuntimeError:
            pass
        return _eastmoney_realtime_fund_snapshot(ticker, last_error)

    lines = [
        f"## Eastmoney fund flow for {ticker}",
        "",
        f"- Security code: {code}",
        "- Unit: yuan; positive values indicate net inflow.",
        "",
        "| Date | Main net inflow | Small-order net inflow | Medium-order net inflow | Large-order net inflow | Super-large net inflow |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows[-row_limit:]:
        fields = str(row).split(",")
        padded = fields + [""] * max(0, 6 - len(fields))
        date, main, small, medium, large, super_large = padded[:6]
        lines.append(
            f"| {date} | {_format_money(main)} | {_format_money(small)} | "
            f"{_format_money(medium)} | {_format_money(large)} | {_format_money(super_large)} |"
        )
    history = "\n".join(lines)
    try:
        realtime = _eastmoney_realtime_fund_snapshot(ticker, None)
    except Exception:  # noqa: BLE001 - the historical table is still useful
        return history
    return f"{history}\n\n{realtime}"


__all__ = [
    "get_cninfo_announcements",
    "get_china_a_share_daily_ohlcv",
    "get_eastmoney_fund_flow",
    "get_eastmoney_realtime_quote",
    "list_china_a_share_stocks",
    "parse_eastmoney_visible_fund_flow_snapshot",
]
