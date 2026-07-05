---
name: pqds-setup
description: Use when configuring pqds API connection in powerquant for the first time, setting PQDS_BASE_URL or PQDS_API_KEY env vars, after receiving a new apikey, or when connectivity / 401 errors suggest the local config is wrong
---

# pqds 客户端连接配置

## 概述

powerquant 是 **Power Quant Data Server (pqds)** 的客户端 — 一个 Claude Code 投资分析技能包，通过 REST API 消费行情/合约/交易日数据。本 skill 引导完成 powerquant 端的连接配置 — 不部署服务端、不连接数据库、不创建 apikey。

## 相关 skill

- 报错排查 / 症状速查 → `pqds-troubleshoot`
- 接口规范 / Python 示例 → `pqds-api`
- 业务分析（K 线/筛选/配对） → `analyze-stock` / `screen-stocks` / `pairs-cointegration` 等

## 何时使用

- 用户首次提到 "用 pqds"、"连 pqds"、"配 pqds"
- 报 401 / 连接拒绝，怀疑本地配置问题
- 拿到新 apikey 需要写入
- 切换 pqds 服务地址（如本地 → 内网）

## 5 步配置闭环

### Step 1: 前置检查（powerquant 自己的环境）

powerquant 是单一 Python 项目（不是 monorepo），依赖由 uv 管理。**不要直接用系统 `python`** — 系统可能是 3.11，但 powerquant 要求 3.12+。

```bash
cd C:/Users/jerri/Documents/powerquant

# Python 3.12+（通过 uv 取的版本，不是系统 python）
uv run python --version
# 预期：Python 3.12.x

# uv 包管理器
uv --version
# 若缺失：powershell 执行 → irm https://astral.sh/uv/install.ps1 | iex
#          或 winget → astral-sh.uv

# 同步依赖（项目根目录直接 uv sync）
uv sync
```

pqds 服务端代码 **不在** powerquant 安装 — 我们只用 `PqdsClient` 包装类通过 REST 调用。所需依赖（httpx、pandas、pydantic-settings、python-dotenv 等）已在 `pyproject.toml` 声明，`uv sync` 一次性装好。

### Step 2: 获取凭证（外部）

apikey 和服务地址都从 **pqds 管理员** 处获取，本 skill 不创建：

- `PQDS_BASE_URL` — 例如 `http://127.0.0.1:8000/api/v1`（本地部署）或 `https://pqds.internal.company.com/api/v1`（内网）
- `PQDS_API_KEY` — 形如 `pk_xxx...`，明文仅创建时显示一次

**注意 base_url 必须含 `/api/v1` 后缀** — `PqdsClient` 内部使用相对路径（如 `/bars`），不再追加前缀。

**安全提示：**
- apikey 等同于密码，不要分享、不要提交到 git、不要写在聊天记录里
- 不同人/不同环境应使用不同 apikey，便于追溯与限流隔离

### Step 3: 写入 `.env`

powerquant 根目录创建/追加 `.env`（**已在 .gitignore 中，不会泄露**）：

```bash
# 路径：C:/Users/jerri/Documents/powerquant/.env
PQDS_BASE_URL=http://127.0.0.1:8000/api/v1
PQDS_API_KEY=pk_xxxxxxxxxxxxxxxxxxxxxxxx
```

**核对清单：**
- ✅ 文件位置：仓库根目录（与 `pyproject.toml` 同级）
- ✅ `.gitignore` 已含 `.env`（确认：`grep '^\.env$' .gitignore`）
- ✅ URL 末尾不要带 `/`（`Settings._strip_trailing_slash` 会兜底，但配置侧保持干净）
- ✅ URL 必须含 `/api/v1`（`PqdsClient` 不会自动追加）
- ✅ 不要写 `PQDS_HOST` / `PQDS_PORT` 等其他变量名 — 只认 `PQDS_BASE_URL` / `PQDS_API_KEY`

**代码读取约定：** `powerquant.config.Settings`（pydantic-settings）自动从 `.env` 加载，前缀 `PQDS_`。所有业务脚本通过 `PqdsClient()` 构造时自动注入 — 无需手动 `os.environ.get`，也无需 `export`。

### Step 4: 健康检查

```bash
cd C:/Users/jerri/Documents/powerquant

# 4a. 服务存活（无需 apikey，curl 直连健康端点）
curl -sS http://127.0.0.1:8000/health
# 预期：{"code":0,"data":{"status":"up"},"msg":"ok"}
# 注意：/health 在 /api/v1 之外（业务前缀外）

# 4b. apikey 自证 — 用内置 CLI
uv run powerquant ping
# 预期：
# ✅ pqds 可达
#   key_id: ak_xxx
#   user_id: ...
#   scopes: [...]
#   rate_limit: {'rpm': 60, 'daily': 10000}
```

**判定：**
- 4a 失败 → 服务端问题或网络，跳 `pqds-troubleshoot` 症状表
- 4b 报 401 → apikey 错/失效，回 Step 2 重新获取
- 4b 报 429 → 限流，等 `Retry-After` 秒后重试
- 4b 成功但 `rate_limit.daily` 接近 0 → 当日配额耗尽，等次日

### Step 5: 真实查询验证

```bash
# 用内置 CLI 取单个标的信息（确认 instrument 元数据流通）
uv run powerquant info 600519.XSHG
# 预期：列出 order_book_id / symbol / type / exchange 等字段
```

或直接调任意业务 skill 验证数据流通（详见下方"完成标志"）：

```bash
# 单股速读（4 面板图 + 报告）
uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG --days 30
```

若返回完整 `report.md` + `chart.png` → 配置完成，可正常使用 6 个业务 skill。

## 常见错误

| 现象 | 根因 | 修复 |
|------|------|------|
| `curl: (7) Failed to connect` | 服务未启动 / URL 错 / 网络 | 核对 `PQDS_BASE_URL`；联系管理员 |
| `ConfigError: PQDS_API_KEY 未配置` | `.env` 缺失或字段空 | 写入 `PQDS_API_KEY=pk_xxx` |
| `401 Unauthorized` | apikey 失效 / header 未传 | 见 Step 4b；apikey 由 `PqdsClient` 自动注入 `X-API-Key` 头，无需手动处理 |
| `KeyError: 'PQDS_API_KEY'` | 在 Python REPL 直接读 `os.environ` | 不要绕过 Settings；用 `from powerquant.config import get_settings; get_settings().api_key` |
| 配置后 git 提示 `.env` 待提交 | `.gitignore` 未生效 | `git check-ignore -v .env` 排查 |
| URL 末尾 `/api/v1` 缺失 → 404 | base_url 写成 `http://127.0.0.1:8000` | 加 `/api/v1` 后缀；或留空使用默认值 |

## 完成标志

5 步全部通过后：
- `/health` 返回 `up`
- `powerquant ping` 返回正确 key_id 与配额
- `powerquant info <symbol>` 返回非空字段
- 至少一次业务 skill（如 `analyze-stock`）生成 `report.md`

→ 切换到 `pqds-api` 查阅接口规范与 Python 示例；或直接调业务 skill 开始分析。
