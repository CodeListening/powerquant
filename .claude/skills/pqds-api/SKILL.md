---
name: pqds-api
description: Use when writing Python code that queries K-line bars, instruments, or trading dates from pqds via the PqdsClient wrapper, when looking up pqds endpoint parameters and response schemas, or when deciding which client method / parameter / pagination approach to use
---

# pqds 数据查询接口使用

## 概述

powerquant 通过 **`PqdsClient`** 包装类调用 **pqds REST API** 获取行情/合约/交易日数据。本文档列出全部接口、字段、约束，以及 6 个 Python 场景片段。所有内容与 `src/powerquant/client.py` 实现一致。

## 相关 skill

- 首次配置 / 连接设置 → `pqds-setup`
- 报错排查 / 症状速查 → `pqds-troubleshoot`
- 业务分析（直接用脚本，无需手写 HTTP） → `analyze-stock` / `screen-stocks` / `pairs-cointegration` 等

## 鉴权（已被 PqdsClient 自动处理）

`PqdsClient` 构造时从 `Settings` 读 `PQDS_API_KEY`，每次请求自动注入：

```http
X-API-Key: pk_xxx
```

业务代码 **永远不要手动拼 header** — 用 `PqdsClient()` 即可。如需直接调 HTTP（调试场景），两种 header **完全等价**：

```http
X-API-Key: pk_xxx
Authorization: Bearer pk_xxx
```

API key 从 pqds 管理员处获取（详见 `pqds-setup`），通过环境变量 `PQDS_API_KEY` 注入。**不要硬编码到代码**。

## PqdsClient 方法表

`PqdsClient` (`src/powerquant/client.py`) 是同步 httpx 客户端，自动处理：
- API key 认证（`X-API-Key` 头）
- 5xx / 429 重试（指数退避 1s, 2s, 4s，最多 `max_retries=3` 次）
- `Retry-After` 头解析
- 限流感知（`X-RateLimit-Remaining < 5` 时主动 sleep）
- 错误分类（`ConfigError` / `NetworkError` / `DataError`）

| 方法 | 等价 REST | 参数 | 返回 | 关键约束 |
|------|----------|------|------|---------|
| `ping()` | `GET /me` | — | `dict` (key_id, user_id, scopes, rate_limit) | 自证 / 查配额 |
| `get_instrument(order_book_id)` | `GET /instruments/{id}` | `order_book_id: str` | `dict` 或抛 `DataError`(404) | 大小写敏感 |
| `list_instruments(type=, date=, skip=, limit=)` | `GET /instruments` | `type: stock/futures/fund/index`（支持别名）；`date: 'YYYY-MM-DD'`；`skip≥0`；`limit 1-1000` | `list[dict]` | 分页必看 `X-Total-Count` |
| `get_bars(symbol, exchange, start, end, adjust=)` | `GET /bars` | `symbol: str`（裸代码）；`exchange: str`；`start/end: date\|str`；`adjust ∈ none\|pre\|post` | `pd.DataFrame` (index=datetime) | 单次 ≤ 1830 天；耗时 > 8s 报 503 |
| `get_trading_dates(start, end)` | `GET /trading-dates` | `start/end: str` | `list[str]` | — |
| `iter_bars_chunks(symbol, exchange, start, end, adjust=, chunk_days=365)` | 多次 `GET /bars` | 同 `get_bars` + `chunk_days` | `Iterator[pd.DataFrame]` | 长 historical 数据自动拆批 |

**type 别名映射**（`TYPE_ALIASES`）：

| 用户友好值 | pqds 实际值 |
|-----------|-----------|
| `stock` / `stocks` | `CS` |
| `futures` / `future` | `Future` |
| `fund` / `etf` | `ETF` |
| `index` | `Index` |

## 元信息接口（与业务隔离）

| 路径 | 鉴权 | 说明 |
|------|------|------|
| `/health`（注意：在 `/api/v1` 之外） | 无 | `{"code":0,"data":{"status":"up"},"msg":"ok"}` |
| `/metrics` | 仅 localhost | Prometheus 格式，外地访问 403 |

## Bar DataFrame 字段

`client.get_bars()` 返回 pandas DataFrame，index 为 datetime，列含：

```python
              open     high     low      close    volume    turnover  open_interest  settlement
ts
2026-07-01  4350.0   4380.0   4340.0   4372.0   1234567.0  5.4e10    987654.0       4365.0
2026-07-02  4372.0   4410.0   4365.0   4400.0   1100234.0  4.8e10    985432.0       4388.0
```

- `open_interest` / `settlement` / `prev_settle` / `limit_up` / `limit_down`：仅期货有，股票为 NaN
- 数据通过 `_unwrap()` 解包 pqds 的 `{code, data, msg}` 包络，直接拿到 bars 列表
- 自动按 `ts` 排序

## Instrument 字段

`order_book_id` 的实际格式因入库数据源而异：
- 老式入库：`A0303`（裸代码，无后缀，大写）
- 新式入库：`RB88.SHFE`（带 `.EXCHANGE` 后缀）或 `600519.XSHG`

调用 `get_instrument(order_book_id)` 前先用 `list_instruments(type=..., limit=5)` 看实际 DB 里 `order_book_id` 字段的写法。

```python
{
  "order_book_id": "600519.XSHG",   # 大小写敏感；格式因入库源而异
  "symbol": "贵州茅台",              # 中文名（不是英文代码！）
  "trading_code": "600519",          # 英文代码
  "underlying_symbol": "600519",     # 股票/ETF 同 trading_code；期货为根符号
  "type": "CS",                      # CS|ETF|LOF|INDX|Future|Spot|Option|Convertible|Repo|REITs|FUND
  "exchange": "XSHG",                # SHFE|DCE|CFFEX|CZCE|GFE|XSHE|XSHG|HK|NYSE|NASDAQ
  "contract_multiplier": 1.0,        # 期货为 10/5 等，股票为 1
  "margin_rate": 1.0,                # 股票 1.0；期货约 0.05-0.15
  "round_lot": 1.0,                  # 最小下单手数
  "market_tplus": 1.0,               # T+N 规则（0=期货，1=A股，0=港股）
  "listed_date": "2001-08-27",
  "de_listed_date": "9999-12-31",    # 退市日，股票未退市时为 far-future
  "maturity_date": null,             # 仅期货
  "start_delivery_date": null,
  "end_delivery_date": null,
  "product": "食品饮料",              # 大类
  "industry_name": "白酒",            # 行业
  "trading_hours": "09:30-11:30,13:00-15:00",
  "index": 0,                        # 内部序号（米筐源）
  "updated_at": "2026-07-09T02:40:28.842000"
}
```

**注意：** `symbol` 在 Instrument 里是**中文名**（如 `贵州茅台`），不要当成英文代码 — 查 `bars` 时用的英文代码在 `trading_code` 字段。

## 关键约束（务必遵守）

| 约束 | 数值 | 触发后果 | 客户端兜底 |
|------|------|---------|----------|
| `get_bars` 单次日期跨度 | ≤ 1830 天（5 年含闰年容错） | 400 `range too large` | 用 `iter_bars_chunks()` 自动拆批 |
| `get_bars` 查询耗时 | ≤ 8s | 503 `query too slow` | 缩小日期范围 |
| 单次响应体 | ≤ 5MB | 413 `response too large` | `list_instruments` 加分页 |
| `list_instruments` `limit` | 1-1000 | 422 validation error | 默认 100，大列表用 500 |
| 同 apikey 总速率 | `rate_limit.rpm`（默认 60） | 429 + `Retry-After` | 自动重试 3 次；主动节流 |
| 同 apikey 每日配额 | `rate_limit.daily`（默认 10000） | 429 + `Retry-After` | 等次日 0 点重置 |
| 单端点速率 | per-(key_id, route) 子限额 | 429 + `X-RouteRateLimit-*` | 自动重试 3 次 |
| `order_book_id` 写法 | 大小写敏感 | 404 或空数据 | 用 `list_instruments` 核对 |
| `get_bars` 的 `symbol` 与 `exchange` | **分开传**，symbol 不带后缀 | 空数据 | — |

## Python 片段

powerquant 已声明全部依赖（`httpx`、`pandas`、`pydantic-settings`、`python-dotenv`），`uv sync` 一次性装好。**不要再用 `requests` 库 — 用 `PqdsClient` 包装类**。

### 共用：构造客户端

```python
from powerquant.client import PqdsClient

# PqdsClient() 自动从 .env 读 PQDS_BASE_URL / PQDS_API_KEY
# 推荐用上下文管理器（自动 close httpx 连接池）
with PqdsClient() as client:
    info = client.ping()
    print(info)
```

`PqdsClient` 内部已处理包络解包、错误分类、重试、限流感知 — 业务代码不需要手动 `_check()` 或 `raise_for_status()`。

错误类型：
- `ConfigError` — 401/403 / apikey 配置错
- `DataError` — 404 / 数据不存在
- `NetworkError` — 5xx / 429 / 超时 / 连接失败（重试 3 次后抛）

```python
from powerquant.exceptions import PowerQuantError, ConfigError, DataError, NetworkError

try:
    with PqdsClient() as c:
        df = c.get_bars("rb2610", "SHFE", "2026-01-01", "2026-06-30")
except ConfigError as e:
    print(f"配置错：{e}")  # apikey 等
except DataError as e:
    print(f"数据不存在：{e}")  # 404
except NetworkError as e:
    print(f"网络/服务错：{e}")  # 5xx / 429 / 超时
```

### 场景 1：取期货日线（最常用）

```python
from datetime import date
from powerquant.client import PqdsClient

with PqdsClient() as c:
    df = c.get_bars(
        symbol="rb2610",
        exchange="SHFE",
        start=date(2026, 1, 1),
        end=date(2026, 6, 30),
        adjust="none",  # none=原始；pre=前复权；post=后复权（股票有效）
    )
print(df.tail())  # pandas DataFrame，列：open/high/low/close/volume/...
```

### 场景 2：查合约元信息（确认 order_book_id 写法）

```python
from powerquant.client import PqdsClient
from powerquant.exceptions import DataError

with PqdsClient() as c:
    try:
        inst = c.get_instrument("600519.XSHG")
        print(inst["symbol"], inst["type"], inst["exchange"])
    except DataError:
        print("合约不存在或已退市")
```

### 场景 3：分页列合约

```python
from powerquant.client import PqdsClient

def list_all_stocks(date: str = "2026-07-08", page_size: int = 500) -> list[dict]:
    """列某日可交易的全部股票。date 格式 'YYYY-MM-DD'。
    page_size 建议 500（/instruments 限 1-1000；太小会爆 RPM 限额）。"""
    items, skip = [], 0
    with PqdsClient() as c:
        while True:
            chunk = c.list_instruments(type="stock", date=date, skip=skip, limit=page_size)
            items.extend(chunk)
            skip += page_size
            if len(chunk) < page_size:
                break
    return items
```

注意：`list_instruments` 不直接返回 `X-Total-Count`（被 `_unwrap()` 剥包络时丢失）。用 `len(chunk) < page_size` 判断是否拉完。

### 场景 4：交易日范围

```python
from powerquant.client import PqdsClient

with PqdsClient() as c:
    dates = c.get_trading_dates("2026-01-01", "2026-06-30")
print(f"{len(dates)} 个交易日")
print(dates[:5], "...", dates[-5:])
```

### 场景 5：自证 / 查剩余配额（限流排查时用）

```bash
# 推荐用 CLI
uv run powerquant ping
```

或 Python：

```python
from powerquant.client import PqdsClient

with PqdsClient() as c:
    info = c.ping()
print(f"key_id: {info['key_id']}")
print(f"rate_limit: {info['rate_limit']}")  # {'rpm': 60, 'daily': 10000}
```

### 场景 6：超 5 年数据，自动拆批拉取

```python
from datetime import date
from powerquant.client import PqdsClient

# iter_bars_chunks 内部按 chunk_days 切分，自动拼接
with PqdsClient() as c:
    frames = list(c.iter_bars_chunks(
        symbol="600519",
        exchange="XSHG",
        start=date(2010, 1, 1),
        end=date(2026, 6, 30),
        adjust="pre",  # 长历史务必前复权
        chunk_days=365,  # 默认值，保守
    ))

import pandas as pd
df = pd.concat(frames).sort_index()
print(f"共 {len(df)} 根 K 线")
```

## 错误处理建议

```python
from powerquant.exceptions import PowerQuantError, ConfigError, DataError, NetworkError

try:
    with PqdsClient() as c:
        df = c.get_bars("rb2610", "SHFE", "2026-01-01", "2026-06-30")
except ConfigError:
    print("apikey 失效，回 pqds-setup 重配")
except DataError as e:
    print(f"数据不存在：{e}")
except NetworkError as e:
    # PqdsClient 已重试 3 次，到这里说明确实连不上
    print(f"网络/服务错（已重试）：{e}")
except PowerQuantError as e:
    # 所有 powerquant 异常的基类
    print(f"未知错误：{e}")
```

更多错误码对照见 `pqds-troubleshoot` 症状速查表。

## 写代码前的检查清单

调用 pqds 前确认：

- [ ] 已通过 `pqds-setup` 完成连接配置（`powerquant ping` 通过）
- [ ] **用 `PqdsClient()` 包装类**，不要直接调 `requests` 或 `httpx`
- [ ] 不硬编码 apikey（`PqdsClient` 自动从 `.env` 读）
- [ ] `get_bars` 单次范围 ≤ 5 年；超 5 年用 `iter_bars_chunks()`
- [ ] `list_instruments` 大列表加分页（`skip` + `limit`）
- [ ] 业务异常用 `try/except PowerQuantError` 捕获，细分用 `ConfigError` / `DataError` / `NetworkError`
- [ ] **优先调业务 skill 脚本**（`scripts/*.py`），不要重造分析逻辑
