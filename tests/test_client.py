"""client 单元测试：用 httpx MockTransport 模拟 pqds。"""

from __future__ import annotations

from datetime import date

import httpx
import pandas as pd
import pytest

from powerquant.config import Settings
from powerquant.client import PqdsClient
from powerquant.exceptions import ConfigError, DataError, NetworkError


def make_settings() -> Settings:
    return Settings(
        api_key="pk_test_abc",
        base_url="http://test/api/v1",
        timeout=5.0,
        max_retries=2,
        rate_limit_remaining_threshold=0,
    )


def make_client(handler, settings=None) -> PqdsClient:
    transport = httpx.MockTransport(handler)
    return PqdsClient(settings=settings or make_settings(), transport=transport)


def test_get_instrument_success():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/api/v1/instruments/600519.XSHG"
        assert req.headers["X-API-Key"] == "pk_test_abc"
        return httpx.Response(200, json={"order_book_id": "600519.XSHG", "name": "贵州茅台"})

    with make_client(handler) as c:
        inst = c.get_instrument("600519.XSHG")
    assert inst["order_book_id"] == "600519.XSHG"


def test_get_instrument_not_found():
    def handler(req):
        return httpx.Response(404, json={"detail": "Not found"})

    with make_client(handler) as c:
        with pytest.raises(DataError):
            c.get_instrument("UNKNOWN.XSHG")


def test_get_instrument_unauthorized():
    def handler(req):
        return httpx.Response(401, json={"detail": "Invalid API key"})

    with make_client(handler) as c:
        with pytest.raises(ConfigError):
            c.get_instrument("600519.XSHG")


def test_get_bars_returns_dataframe():
    sample = [
        {"ts": "2024-01-01", "open": 100, "high": 101, "low": 99, "close": 100.5, "volume": 1000},
        {"ts": "2024-01-02", "open": 100.5, "high": 102, "low": 100, "close": 101.5, "volume": 1100},
        {"ts": "2024-01-03", "open": 101.5, "high": 103, "low": 101, "close": 102.5, "volume": 1200},
    ]

    def handler(req):
        assert req.url.path == "/api/v1/bars"
        params = dict(req.url.params)
        assert params["symbol"] == "600519"
        assert params["exchange"] == "XSHG"
        assert params["adjust"] == "pre"
        return httpx.Response(200, json=sample)

    with make_client(handler) as c:
        df = c.get_bars("600519", "XSHG", date(2024, 1, 1), date(2024, 1, 31), adjust="pre")

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 3
    assert "close" in df.columns
    assert df["close"].iloc[-1] == 102.5


def test_get_bars_empty():
    def handler(req):
        return httpx.Response(200, json=[])

    with make_client(handler) as c:
        df = c.get_bars("600519", "XSHG", date(2024, 1, 1), date(2024, 1, 31))
    assert df.empty
    assert "close" in df.columns


def test_get_bars_invalid_adjust():
    with make_client(lambda req: httpx.Response(200, json=[])) as c:
        with pytest.raises(ValueError):
            c.get_bars("600519", "XSHG", date(2024, 1, 1), date(2024, 1, 31), adjust="invalid")


def test_retry_on_500():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        if calls["n"] < 2:
            return httpx.Response(500, text="Internal error")
        return httpx.Response(200, json={"ok": True})

    with make_client(handler) as c:
        result = c.ping()
    assert result == {"ok": True}
    assert calls["n"] == 2


def test_retry_exhausted_on_500():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(500, text="Always broken")

    with make_client(handler) as c:
        with pytest.raises(NetworkError):
            c.ping()
    assert calls["n"] == 3  # max_retries=2 + 初始 1


def test_retry_on_429_with_retry_after():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        if calls["n"] < 2:
            return httpx.Response(429, headers={"Retry-After": "0"}, text="Too many requests")
        return httpx.Response(200, json={"ok": True})

    with make_client(handler) as c:
        result = c.ping()
    assert result == {"ok": True}


def test_retry_exhausted_on_429():
    def handler(req):
        return httpx.Response(429, headers={"Retry-After": "0"}, text="Limited")

    with make_client(handler) as c:
        with pytest.raises(NetworkError):
            c.ping()


def test_list_instruments_with_filters():
    sample = {"code": 0, "data": [{"order_book_id": "600519.XSHG", "symbol": "贵州茅台"}]}

    def handler(req):
        params = dict(req.url.params)
        # 用户友好 'stock' 应被映射为 pqds 的 'CS'
        assert params["type"] == "CS"
        assert params["limit"] == "10"
        return httpx.Response(200, json=sample)

    with make_client(handler) as c:
        result = c.list_instruments(type="stock", limit=10)
    assert len(result) == 1
    assert result[0]["order_book_id"] == "600519.XSHG"


def test_get_trading_dates():
    def handler(req):
        return httpx.Response(200, json=["2024-01-02", "2024-01-03", "2024-01-04"])

    with make_client(handler) as c:
        dates = c.get_trading_dates("2024-01-01", "2024-01-05")
    assert len(dates) == 3


def test_connection_error_retries():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        raise httpx.ConnectError("Connection refused")

    with make_client(handler) as c:
        with pytest.raises(NetworkError):
            c.ping()
    assert calls["n"] == 3  # max_retries=2 + 初始 1


def test_timeout_retries():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        raise httpx.ReadTimeout("Read timed out")

    with make_client(handler) as c:
        with pytest.raises(NetworkError):
            c.ping()
