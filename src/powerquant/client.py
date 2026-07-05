"""pqds HTTP 客户端。

同步 httpx，自动处理：
    - API key 认证（X-API-Key 头）
    - 5xx / 429 重试（指数退避 1s, 2s, 4s）
    - Retry-After 头
    - 限流感知（X-RateLimit-Remaining）
    - 错误分类（ConfigError / NetworkError / DataError）
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any, Iterator

import httpx
import pandas as pd

from powerquant.config import Settings, get_settings
from powerquant.exceptions import ConfigError, DataError, NetworkError


class PqdsClient:
    """pqds REST API 同步客户端。

    用法：
        client = PqdsClient()  # 自动从 .env 读取配置
        df = client.get_bars("600519", "XSHG", date(2024,1,1), date(2024,12,31))
        inst = client.get_instrument("600519.XSHG")
    """

    USER_AGENT = "PowerQuant/0.1"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._transport = transport
        self._client: httpx.Client | None = None

    def __enter__(self) -> "PqdsClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def _get_http_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self._settings.base_url,
                timeout=httpx.Timeout(self._settings.timeout),
                headers={
                    "X-API-Key": self._settings.api_key,
                    "User-Agent": self.USER_AGENT,
                    "Accept": "application/json",
                },
                transport=self._transport,
            )
        return self._client

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        """带重试 + 限流感知的请求。"""
        client = self._get_http_client()
        max_retries = self._settings.max_retries
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                self._maybe_sleep_for_rate_limit(client)
                resp = client.request(method, path, **kwargs)

                if resp.status_code == 429:
                    if attempt < max_retries:
                        wait = self._parse_retry_after(resp, attempt)
                        time.sleep(wait)
                        continue
                    raise NetworkError(f"pqds 限流（429），已重试 {max_retries} 次。请稍后再试或联系运营方提升配额。")

                if 500 <= resp.status_code < 600:
                    if attempt < max_retries:
                        wait = 2**attempt  # 1s, 2s, 4s
                        time.sleep(wait)
                        continue
                    raise NetworkError(f"pqds 服务异常（{resp.status_code}）：{resp.text[:200]}")

                return resp

            except httpx.TimeoutException as e:
                last_exc = e
                if attempt < max_retries:
                    time.sleep(2**attempt)
                    continue
                raise NetworkError(f"pqds 请求超时（{self._settings.timeout}s）。建议缩短时间范围或重试。") from e
            except httpx.ConnectError as e:
                last_exc = e
                if attempt < max_retries:
                    time.sleep(2**attempt)
                    continue
                raise NetworkError(f"无法连接 pqds（{self._settings.base_url}）。请检查网络或服务可达性。") from e

        # 不应到达
        raise NetworkError(f"pqds 请求失败：{last_exc}")

    def _maybe_sleep_for_rate_limit(self, client: httpx.Client) -> None:
        """读 X-RateLimit-Remaining，低于阈值时主动等待。

        通过一次轻量 HEAD 请求 /me 获取限流头。如果失败静默忽略。
        """
        threshold = self._settings.rate_limit_remaining_threshold
        if threshold <= 0:
            return
        try:
            probe = client.get("/me")
            remaining = probe.headers.get("X-RateLimit-Remaining")
            if remaining is not None:
                try:
                    if int(remaining) < threshold:
                        time.sleep(1.0)
                except ValueError:
                    pass
        except Exception:
            pass  # 限流探测失败不应影响主请求

    def _parse_retry_after(self, resp: httpx.Response, attempt: int) -> float:
        """解析 Retry-After 头（秒数）。"""
        val = resp.headers.get("Retry-After")
        if val is not None:
            try:
                return max(float(val), 0.5)
            except ValueError:
                pass
        return float(2**attempt)

    @staticmethod
    def _handle_error_status(resp: httpx.Response, resource: str) -> None:
        """将 4xx 转成对应的 PowerQuant 异常。"""
        if resp.status_code == 401:
            raise ConfigError("API key 无效（401）。请检查 .env 中的 PQDS_API_KEY，或联系运营方。")
        if resp.status_code == 403:
            raise ConfigError(f"无权访问 {resource}（403）。可能 key 已过期或权限不足。")
        if resp.status_code == 404:
            raise DataError(f"{resource} 不存在（404）。")
        if resp.status_code >= 400:
            raise NetworkError(f"请求 {resource} 失败（{resp.status_code}）：{resp.text[:200]}")

    @staticmethod
    def _unwrap(resp: httpx.Response) -> Any:
        """剥 pqds 响应包络 {"code":0,"data":...,"msg":"ok"}。

        - 标准包络：返回 data 字段
        - 已是裸 list/dict：原样返回
        """
        body = resp.json()
        if isinstance(body, dict) and "code" in body and "data" in body:
            return body["data"]
        return body

    # ---------------- 公共 API ----------------

    def ping(self) -> dict[str, Any]:
        """健康检查：GET /me。返回账户信息。"""
        resp = self._request("GET", "/me")
        self._handle_error_status(resp, "/me")
        return self._unwrap(resp)

    def get_instrument(self, order_book_id: str) -> dict[str, Any]:
        """获取单个标的的元数据。"""
        resp = self._request("GET", f"/instruments/{order_book_id}")
        self._handle_error_status(resp, f"标的 {order_book_id}")
        return self._unwrap(resp)

    # 用户友好 type → pqds 实际 type 值
    TYPE_ALIASES = {
        "stock": "CS",  # Common Stock
        "stocks": "CS",
        "futures": "Future",
        "future": "Future",
        "fund": "ETF",
        "etf": "ETF",
        "index": "Index",
    }

    def _normalize_type(self, t: str | None) -> str | None:
        if t is None:
            return None
        return self.TYPE_ALIASES.get(t.lower(), t)

    def list_instruments(
        self,
        *,
        type: str | None = None,
        date: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """列出标的，可按类型/日期过滤。

        type 支持用户友好别名：
            stock / stocks  → CS（普通股票）
            futures / future → Future
            fund / etf      → ETF
            index           → Index
        """
        params: dict[str, Any] = {"skip": skip, "limit": limit}
        normalized = self._normalize_type(type)
        if normalized is not None:
            params["type"] = normalized
        if date is not None:
            params["date"] = date
        resp = self._request("GET", "/instruments", params=params)
        self._handle_error_status(resp, "/instruments")
        data = self._unwrap(resp)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "items" in data:
            return data["items"]
        return []

    def get_bars(
        self,
        symbol: str,
        exchange: str,
        start: date | str,
        end: date | str,
        adjust: str = "none",
    ) -> pd.DataFrame:
        """获取 K 线数据，返回 DataFrame。

        参数：
            symbol: 标的代码（不带交易所后缀），如 "600519"
            exchange: 交易所代码，如 "XSHG" / "XSHE" / "SHFE"
            start, end: 起止日期（date 对象或 YYYY-MM-DD 字符串）
            adjust: 复权类型 "none" / "pre" / "post"

        返回：
            pd.DataFrame，index= datetime，列：open, high, low, close, volume, amount 等
        """
        if adjust not in ("none", "pre", "post"):
            raise ValueError(f"adjust 只能是 none/pre/post，收到 {adjust!r}")

        params = {
            "symbol": symbol,
            "exchange": exchange,
            "start": _format_date(start),
            "end": _format_date(end),
            "adjust": adjust,
        }
        resp = self._request("GET", "/bars", params=params)
        self._handle_error_status(resp, f"{symbol}.{exchange} K线")

        data = self._unwrap(resp)
        rows = data if isinstance(data, list) else (data or {}).get("bars") or []

        if not rows:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

        df = pd.DataFrame(rows)
        if "ts" in df.columns:
            df["ts"] = pd.to_datetime(df["ts"])
            df = df.set_index("ts")
        elif "datetime" in df.columns:
            df["datetime"] = pd.to_datetime(df["datetime"])
            df = df.set_index("datetime")
        elif "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date")

        df = df.sort_index()
        return df

    def get_trading_dates(self, start: str, end: str) -> list[str]:
        """获取交易日列表。"""
        params = {"start": _format_date(start), "end": _format_date(end)}
        resp = self._request("GET", "/trading-dates", params=params)
        self._handle_error_status(resp, "/trading-dates")
        data = self._unwrap(resp)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "dates" in data:
            return data["dates"]
        return []

    def iter_bars_chunks(
        self,
        symbol: str,
        exchange: str,
        start: date | str,
        end: date | str,
        adjust: str = "none",
        chunk_days: int = 365,
    ) -> Iterator[pd.DataFrame]:
        """分块拉取长历史数据，避免触发 MAX_BARS_RANGE_DAYS 限制。

        pqds 限制单次最多 1830 天（366*5）的 K 线范围，默认 chunk 365 天保守取值。
        """
        start_d = _to_date(start)
        end_d = _to_date(end)
        cursor = start_d
        from datetime import timedelta

        while cursor <= end_d:
            chunk_end = min(end_d, cursor + timedelta(days=chunk_days))
            yield self.get_bars(symbol, exchange, cursor, chunk_end, adjust)
            cursor = chunk_end + timedelta(days=1)


def _format_date(d: date | str) -> str:
    if isinstance(d, str):
        return d
    return d.strftime("%Y-%m-%d")


def _to_date(d: date | str) -> date:
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d))
