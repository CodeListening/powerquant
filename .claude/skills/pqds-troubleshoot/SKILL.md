---
name: pqds-troubleshoot
description: Use when pqds API calls fail with HTTP 401/403/404/413/422/429/503, requests timeout or refused, queries return empty unexpectedly, or rate-limit / apikey / data-missing issues are suspected
---

# pqds 连接与查询问题排查

## 概述

powerquant 作为 pqds API 客户端，常见故障分为三类：**网络/服务**、**鉴权/限流**、**参数/数据**。本 skill 用症状速查表 + 诊断命令快速定位根因。

## 相关 skill

- 首次配置 / 连接设置 → `pqds-setup`
- 接口规范 / 参数细节 → `pqds-api`

## 症状速查表（核心）

按 HTTP 状态码或现象查表，定位 → 修复。

| 现象 | Code | 根因 | 修复入口 |
|------|------|------|---------|
| `curl: (7) Failed to connect` / `Connection refused` | — | 服务未启动 / URL 错 / 网络不通 | 核对 `PQDS_BASE_URL`；管理员确认服务状态 |
| `curl: (28) timeout` | — | 网络抖动 / 防火墙 / 查询过大 | 缩小范围；网络排查 |
| `ConfigError: PQDS_API_KEY 未配置` | — | `.env` 缺失或字段空 | 回 `pqds-setup` Step 3 写入 |
| `{"msg":"缺少 apikey"}` | 401 | header 未传 | `PqdsClient` 会自动注入 `X-API-Key`，检查是否绕过了 client 直接调 |
| `{"msg":"无效 apikey"}` | 401 | apikey 错 / 已撤销 / 已过期 | 回 `pqds-setup` Step 2 重新获取 |
| 限流响应 + `Retry-After` 头 | 429 | 总 RPM 或每日配额用完 | 降低频率；缓存结果；申请提额 |
| `{"msg":"超过端点限流"}` + `X-RouteRateLimit-*` | 429 | 单端点突发（同 key 高 QPS） | 该端点降速，看 `X-RouteRateLimit-Limit` |
| `not found` | 404 | `order_book_id` 错 / URL 拼错 | 用 `/instruments` 核对 ID 写法 |
| `end must be >= start` | 400 | 日期参数顺序错 | `start` ≤ `end` |
| `range too large: X days > 1830` | 400 | `/bars` 单次超 5 年 | 用 `client.iter_bars_chunks()` 拆批 |
| `validation error` + `errors` 字段 | 422 | 参数类型/格式错 | 看 errors 详情；日期必须 `YYYY-MM-DD` |
| `response too large: X bytes > 5MB limit` | 413 | 响应体超 5MB | `/instruments` 加分页；`/bars` 缩小日期范围 |
| `query too slow: Xs` | 503 | 查询耗时 > 8s | 缩小日期范围；联系管理员看索引 |
| `get_bars()` 返回空 DataFrame | 200 | symbol/exchange 写法错；该日期无数据；数据未采集 | 用 `client.get_instrument()` 核对正确写法；换日期试 |
| `/bars` 返回 `Internal Server Error` | 500 | pqds 服务端 bug：TDengine 表不存在时未捕获 | 用 `/instruments` 确认合约存在；联系管理员 |
| `powerquant ping` 显示 `rate_limit.daily` 接近 0 | 200 | 每日配额耗尽 | 等次日 0 点重置；提额 |
| 周期性 503 / 持续慢 | 503 | 服务端索引/性能 | 联系管理员；检查是否高峰时段 |

## 诊断命令

按顺序排查，逐步缩小范围。

### 1. 服务存活（无需 apikey）

```bash
curl -sS http://127.0.0.1:8000/health
# 预期 {"code":0,"data":{"status":"up"},"msg":"ok"}
# 注意：/health 在 /api/v1 之外
```

失败 → 服务端或网络层问题，跳到「网络层诊断」。

### 2. apikey 自证（鉴权链路）

```bash
cd C:/Users/jerri/Documents/powerquant
uv run powerquant ping
```

- 401 → apikey 失效（`ConfigError` 包装）
- 429 → 看响应头 `Retry-After` 和 `X-RateLimit-Remaining`
- 200 → 鉴权 OK，问题在具体接口调用

### 3. 网络层诊断

```bash
# TCP 连通性
ping 127.0.0.1

# TCP 端口
curl -v --connect-timeout 5 http://127.0.0.1:8000/health 2>&1 | grep -E "Connected|refused|timed out"

# 路由（如果在 VPN/内网）
traceroute $(echo $PQDS_BASE_URL | sed -E 's|^https?://||; s|[:/].*$||')
```

### 4. 配置加载检查

```bash
cd C:/Users/jerri/Documents/powerquant
uv run python -c "from powerquant.config import get_settings; s = get_settings(); print('URL:', s.base_url); print('KEY prefix:', s.api_key[:8])"
```

报 `ConfigError: PQDS_API_KEY 未配置` → `.env` 未加载或字段空。修复方式：
- 检查 `.env` 在仓库根目录（与 `pyproject.toml` 同级）
- 检查 `.env` 含 `PQDS_API_KEY=pk_xxx` 一行
- 确认 `PQDS_BASE_URL` 含 `/api/v1` 后缀

### 5. 限流响应头详情（排查 429）

**重要：** pqds 只在 429 响应中返回限流头，200 响应不含 `X-RateLimit-*` / `X-RouteRateLimit-*`。要查实际限流状态：

```bash
# 触发一次 429 并观察头（谨慎，会消耗配额）
curl -sS -D - http://127.0.0.1:8000/api/v1/me \
  -H "X-API-Key: $PQDS_API_KEY" \
  -o /dev/null | grep -iE "ratelimit|retry"
```

或者用 `powerquant ping` 查配置的配额（不需触发 429）：

```bash
uv run powerquant ping
# 看 rate_limit.rpm / rate_limit.daily — 这是配置的限额，不是剩余
```

429 时返回的限流头：
- `X-RateLimit-Limit` — 格式 `"60;daily=10000"`（RPM;daily=每日配额）
- `X-RateLimit-Remaining` — RPM 剩余
- `X-RateLimit-Daily-Remaining` — 当日剩余配额
- `X-RouteRateLimit-Limit` / `X-RouteRateLimit-Route` / `X-RouteRateLimit-Remaining` — 单端点子限额
- `Retry-After` — 重试等待秒数（默认 60）

pqds 不返回 `X-RateLimit-Reset`（无重置时间戳，RPM 桶每秒恢复，daily 在 UTC 0 点重置）。

**客户端主动节流：** `PqdsClient` 在每次请求前会做 `_maybe_sleep_for_rate_limit()` — 当 `X-RateLimit-Remaining < 5` 时主动 `time.sleep(1)`。阈值由 `Settings.rate_limit_remaining_threshold` 控制（默认 5，设 0 关闭）。

### 6. 空数据排查（数据流通问题）

```bash
# 6a. 用 list_instruments 核对 order_book_id 写法
uv run python -c "
from powerquant.client import PqdsClient
with PqdsClient() as c:
    insts = c.list_instruments(type='stock', limit=5)
    for i in insts:
        print(i['order_book_id'], '|', i.get('symbol'), '|', i.get('exchange'))
"

# 6b. 取少量 bars 验证
uv run python -c "
from powerquant.client import PqdsClient
with PqdsClient() as c:
    df = c.get_bars('rb2610', 'SHFE', '2026-07-01', '2026-07-08')
    print(df)
"
```

注意 `order_book_id` 大小写敏感，且格式因入库源而异：可能是 `600519.XSHG`（带后缀，米筐源）或 `A0303`（裸代码）。先看 `list_instruments` 返回值的实际写法，再据此查 `get_instrument(order_book_id)` 或 `get_bars(symbol, exchange)`。

## 常见故障修复路径

### 故障 A：401 Unauthorized

1. 用 `powerquant ping` 重新自证 → 仍 401 则 apikey 已撤销
2. 检查 `.env` 中 `PQDS_API_KEY` 是否完整（不是只前缀）
3. 联系 pqds 管理员重置

### 故障 B：429 Too Many Requests

1. 看响应头 `Retry-After` → 等待（`PqdsClient` 自动重试 3 次）
2. 区分总配额 vs 单端点配额：
   - 总配额（`X-RateLimit-Remaining: 0`）→ 降低整体频率或等次日
   - 单端点（`X-RouteRateLimit-Remaining: 0`）→ 该端点降速，其他端点不受影响
3. 代码侧加缓存（同 symbol/exchange/range 的 `get_bars` 结果可缓存）
4. 长期方案：申请提高 `rate_limit.rpm` / `rate_limit.daily`

### 故障 C：503 Slow Query

1. 看响应 `msg: "query too slow: X.Xs. narrow the range."`
2. `/bars` 单次范围控制在 1 年内（保守）
3. 超过 1 年的数据用拆批：`client.iter_bars_chunks(symbol, exchange, start, end, chunk_days=365)`
4. 持续 503 联系管理员检查 TDengine 索引

### 故障 D：返回空数据（空 DataFrame）

排查顺序：
1. `get_bars(symbol, exchange, ...)` 的 `symbol` 是否裸代码（如 `600519`），`exchange` 是否独立传（如 `XSHG`），不要带 `.XSHG` 后缀
2. `order_book_id`（用于 `get_instrument`）大小写是否正确（用 `list_instruments` 核对）
3. `start`/`end` 是否在该合约上市期间
4. 该日期是否真的有数据（采集器可能未跑）

### 故障 E：413 Response Too Large

1. `list_instruments` 必须分页（`skip` + `limit`，看 `X-Total-Count` 头）
2. `get_bars` 不要拉全历史，按需取范围
3. 单次响应体控制在 1MB 内较稳

### 故障 F：ConfigError 配置错误

```bash
ConfigError: PQDS_API_KEY 未配置。请在项目根目录的 .env 文件中设置 PQDS_API_KEY=pk_xxx
```

1. 检查 `.env` 文件存在且位于仓库根目录
2. 检查 `.env` 含 `PQDS_API_KEY=pk_xxx`（不是 `PQ_API_KEY` 或其他变体）
3. 检查 `PQDS_BASE_URL` 含 `/api/v1` 后缀
4. 用 `uv run python -c "from powerquant.config import get_settings; print(get_settings())"` 查看实际加载的配置

## 何时升级到联系 pqds 管理员

- `/health` 返回非 `up` 或超时 → 服务端问题
- 多个不同 apikey 同样 401 → 服务端 apikey 库问题
- 持续 503（多次重试无效）→ 性能/索引问题
- 502/504 持续 → 反向代理或网关故障
- 数据大面积缺失 → 采集器故障

## 收集报错信息（提 issue / 找管理员前准备）

```bash
cd C:/Users/jerri/Documents/powerquant

echo "=== /health ==="
curl -sS http://127.0.0.1:8000/health

echo -e "\n=== powerquant ping ==="
uv run powerquant ping

echo -e "\n=== 失败的请求（Python 直调，绕开 client）==="
uv run python -c "
import httpx, os
from powerquant.config import get_settings
s = get_settings()
r = httpx.get(
    f'{s.base_url}/bars',
    params={'symbol': 'XXX', 'exchange': 'XXX', 'start': '2026-01-01', 'end': '2026-01-31'},
    headers={'X-API-Key': s.api_key},
    timeout=10,
)
print('status:', r.status_code)
print('headers:', dict(r.headers))
print('body:', r.text[:500])
"

echo -e "\n=== 环境变量（脱敏）==="
uv run python -c "from powerquant.config import get_settings; s = get_settings(); print('PQDS_BASE_URL=', s.base_url); print('PQDS_API_KEY prefix=', s.api_key[:8] + '...')"
```

**切勿** 完整 apikey 发给任何人 — 永远只发前 8 字符前缀。
