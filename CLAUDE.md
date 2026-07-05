# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PowerQuant — Claude Code 投资分析技能包。把 [pqds](https://gitee.com/power-quant/power-quant-data-server) 行情数据服务封装成 6 个技能，让非专业用户在 Claude Code 里直接做投资分析。

```
                ┌──────────────────────────────────────┐
                │  Claude Code (AI)                    │
                │   ├─ .claude/skills/  (6 个技能)     │
                │   └─ .claude/commands/ (快捷命令)    │
                └──────────────┬───────────────────────┘
                               │ 调用 scripts/*.py
                               ▼
                ┌──────────────────────────────────────┐
                │  src/powerquant/   核心库             │
                │   ├─ client.py     PqdsClient        │
                │   ├─ config.py     Settings (.env)   │
                │   ├─ indicators.py 技术指标           │
                │   ├─ plotting.py   matplotlib 绘图   │
                │   ├─ report.py     Markdown 报告     │
                │   └─ stats.py      统计（ADF / 半衰期）│
                └──────────────┬───────────────────────┘
                               │ HTTPS + X-API-Key
                               ▼
                       pqds 远程服务
                  (运营方托管 / API key 鉴权)
```

## 6 个技能

| 技能 | 触发场景 | 输出 |
|------|---------|------|
| `query-symbol` | 用户提到股票/期货名称（"茅台"、"螺纹钢主力"）→ 解析到代码 | 匹配标的列表 |
| `analyze-stock` | "分析下 600519" / "茅台怎么样" | 4 面板图 + Markdown 速读 |
| `analyze-sector` | "看看白酒板块" / "银行股谁最强" | 5d/20d 排名图 + 对比表 |
| `screen-stocks` | "找近期涨幅大且量能放大的股票" | 排名图 + Top 结果表 |
| `pairs-cointegration` | "茅台和五粮液能不能做配对交易" | 价差图 + β + p-value + 半衰期 |
| `futures-arb` | "螺纹钢跨期套利" / "金银比" | 价差图 + Z-score + 阈值 |

每个技能统一输出到 `output/{今天}/{...}/`：Markdown 报告 + PNG 图表。

## Build & Run

```bash
uv sync                                 # 安装依赖
cp .env.example .env                    # 配置 apikey
uv run pytest tests/ -v                 # 测试
uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG
```

## Lint

```bash
uv run ruff check .
uv run ruff format --check .
```

## Architecture Deep-Dive

### PqdsClient (`src/powerquant/client.py`)

同步 httpx 客户端，自动处理：
- API key 认证（`X-API-Key` header）
- 5xx / 429 重试（指数退避 1s / 2s / 4s）
- `Retry-After` 头解析
- 限流感知（`X-RateLimit-Remaining` 主动 sleep，仅当 200 响应含该头时生效）
- 错误分类：`ConfigError` / `NetworkError` / `DataError`

主要方法：
- `ping()` — GET /me 健康检查
- `get_instrument(order_book_id)` — 单标的元数据
- `list_instruments(type, date, skip, limit)` — 列出标的（支持 stock/futures/fund/index 别名）
- `get_bars(symbol, exchange, start, end, adjust)` — K 线 DataFrame
- `get_trading_dates(start, end)` — 交易日列表
- `iter_bars_chunks(...)` — 分块拉取长历史，避开 1830 天单次上限

### Settings (`src/powerquant/config.py`)

pydantic-settings 自动加载 `.env`，prefix `PQDS_`：
- `PQDS_API_KEY`（必填，形如 `pk_xxx`）
- `PQDS_BASE_URL`（默认 `http://127.0.0.1:8000/api/v1`）
- `PQDS_TIMEOUT`（默认 30s）
- `PQDS_MAX_RETRIES`（默认 3）

### 技能 → 脚本 → 核心库的依赖链

```
.claude/skills/xxx/SKILL.md   # 触发条件 + 工作流文档
        ↓
scripts/xxx.py                # argparse CLI，调用核心库
        ↓
src/powerquant/               # 业务逻辑（client + indicators + plotting + ...）
        ↓
pqds 远程服务
```

技能文件本身**不包含业务逻辑**，只是告诉 AI「何时触发 + 调哪个脚本」。

## Conventions

详细规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。要点：

- Python 3.12+，ruff lint (`E,W,F,I,UP`)，line-length 120；通过 uv 管理依赖
- 提交规范：Conventional Commits（`feat`/`fix`/`refactor`/`docs`/`test`/`chore`），scope 用 `client` / `skill` / `script` / `chart` 等
- 新功能必须带测试（pytest，覆盖正常路径 + 关键边界）

## 文档分层（强制）

PowerQuant 公开开源。仓库内容必须区分：

| 类别 | 位置 | 入库 |
|------|------|------|
| 用户向文档 | `docs/`、`README.md`、`CLAUDE.md`、`CONTRIBUTING.md` | ✅ |
| AI 协作配置 | `.claude/`（skills、commands、settings） | ✅ |
| 开发过程产物 | `docs/superpowers/` | ❌（已 .gitignore） |
| 凭证 | `.env`、`*.pem`、`*.key` | ❌ |

**AI 协作产出的设计 spec、brainstorm 记录、debug 笔记一律写到 `docs/superpowers/`**，不进 git。详见 [.claude/README.md](.claude/README.md)。

## External Dependencies

- **pqds**：行情数据服务（远程 HTTP REST API，运营方托管）
- **httpx**：同步 HTTP 客户端
- **pandas / numpy**：数据处理
- **matplotlib**：图表生成
- **statsmodels / arch**：统计建模（ADF 检验、GARCH）
- **pydantic / pydantic-settings**：配置 + 数据模型
