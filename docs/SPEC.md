# PowerQuant 设计文档

**版本**：v0.1（MVP）
**日期**：2026-07-05
**作者**：Jerri + Claude
**仓库**：https://gitee.com/power-quant/powerquant.git

---

## 0. 项目定位

PowerQuant 是 **Claude Code 投资分析技能包**，给非专业用户用的「AI 投资分析工作台」。

- **形态**：Claude Code 技能包（markdown SKILL.md + Python 脚本）
- **数据源**：远程 pqds 服务（运营方集中托管，客户用 API key 接入）
- **运行环境**：本地 Python 3.12 + uv 管理依赖
- **目标用户**：付费客户（产品化，需考虑安装体验）
- **不做什么**：不做实时行情推送、不做下单交易、不做投顾建议

---

## 1. MVP 技能清单

| # | 技能 | 类型 | 解决什么 |
|---|------|------|---------|
| 1 | query-symbol | 数据基础 | 名称 → 代码（"茅台" → `600519.XSHG`） |
| 2 | analyze-stock | 单股速读 | 一键趋势/动能/风险四联图 + Markdown 速读 |
| 3 | analyze-sector | 板块扫描 | 多股横向对比 + 龙头识别 + 强弱排名 |
| 4 | screen-stocks | 多股排查 | 按指标（涨幅/量能/波动）筛选全市场 |
| 5 | pairs-cointegration | 协整套利 | 双标的价差平稳性 + 半衰期 + 阈值 |
| 6 | futures-arb | 期货品种套利 | 跨期/跨品种价差 + 历史分位 + Z-score |

每个技能输出统一格式：**Markdown 报告 + PNG 图表**，落 `output/{date}/{symbol}/`。

---

## 2. 目录结构

```
powerquant/
├── README.md
├── pyproject.toml + uv.lock
├── .env.example
├── install.sh                       # 一键安装
│
├── .claude/
│   ├── skills/                      # 6 份 SKILL.md
│   └── commands/                    # 6 份快捷命令 markdown
│
├── src/powerquant/                  # Python 实现
│   ├── __init__.py
│   ├── config.py                    # .env 读取
│   ├── client.py                    # pqds HTTP 客户端（重试/限流感知）
│   ├── indicators.py                # MA/MACD/RSI/Boll
│   ├── stats.py                     # 协整/ADF/半衰期/Z-score
│   ├── plotting.py                  # 统一 matplotlib 风格
│   ├── report.py                    # Markdown 落盘
│   ├── cli.py                       # python -m powerquant 入口
│   └── data/sectors.csv             # 板块成分股静态表（MVP）
│
├── scripts/                         # 技能调用的入口
│   ├── query_symbol.py
│   ├── analyze_stock.py
│   ├── analyze_sector.py
│   ├── screen_stocks.py
│   ├── pairs_cointegration.py
│   └── futures_arb.py
│
├── tests/                           # 单测 + fixture
├── docs/                            # INSTALL.md + SKILL-DEV.md
└── output/                          # 客户运行结果（gitignore）
```

**设计原则**：
- `.claude/skills/` 只写「触发条件 + 工作流」，调 `uv run python scripts/xxx.py`
- `src/powerquant/` 是个完整 Python 包，客户写自定义技能时可直接 import

---

## 3. pqds 客户端设计

### 3.1 接口契约（client.py）

```python
class PqdsClient:
    def get_instrument(self, order_book_id: str) -> dict
    def list_instruments(self, *, type: str|None, date: str|None, skip: int, limit: int) -> list[dict]
    def get_bars(self, symbol: str, exchange: str, start: date, end: date, adjust: str="none") -> pd.DataFrame
    def get_trading_dates(self, start: str, end: str) -> list[str]
```

### 3.2 关键设计点

- **同步 httpx**：技能脚本是 CLI 进程，不需要 async
- **重试**：5xx + 429 指数退避（1s, 2s, 4s），尊重 Retry-After 头
- **限流感知**：读 `X-RateLimit-Remaining` 头，低于阈值（默认 5）时主动 sleep
- **超时**：默认 30s（pqds SLOW_REQUEST_THRESHOLD_SEC = 8s，留余地）
- **API key**：从 `.env` 读，缺失时给清晰报错（不静默失败）
- **DataFrame 转换**：`get_bars` 直接返回 `pd.DataFrame`，index=ts datetime

---

## 4. 客户安装流程

```bash
# 1. clone
git clone https://gitee.com/power-quant/powerquant.git
cd powerquant

# 2. 装依赖（需要 uv + Python 3.12）
uv sync

# 3. 配置 API key
cp .env.example .env
# 编辑 .env 填入 PQDS_API_KEY=pk_xxx

# 4. 注册技能到 Claude Code
# 选项 A：把 powerquant/.claude 软链到 ~/.claude
# 选项 B：在 ~/.claude/settings.json 加 plugin 路径
./install.sh   # 自动判断并配置

# 5. 验证
uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG
```

`install.sh` 检测项：
- ✅ uv 已装
- ✅ Python 3.12+
- ✅ pqds 可达（`/api/v1/me` 用 key 测一次）
- ✅ Claude Code 配置路径存在

---

## 5. 错误处理策略

| 场景 | 行为 |
|------|------|
| API key 缺失 | 报错 + 指向 `.env` 配置文档 |
| API key 无效（401） | 报错 + 提示联系运营方 |
| pqds 不可达（连接超时） | 重试 3 次 + 报错 + 给出健康检查命令 |
| 限流（429） | 读 Retry-After，sleep 后重试；多次 429 报错 |
| 慢请求（503） | 报错 + 建议缩短时间范围 |
| 标的代码不存在（404） | 调 query-symbol 模糊匹配，提示候选 |
| 数据为空（200 但 0 行） | 报告里写"无数据"，不崩 |
| 计算异常（如协整数据不足） | 报错 + 给出最小数据要求 |

所有错误用 `PowerQuantError` 基类，子类区分网络/数据/配置错误。

---

## 6. 测试策略

- **单元测试**：indicators / stats / report 用 fixture 数据测
- **客户端测试**：mock httpx，不依赖真实 pqds
- **集成测试**（CI/手动）：用 staging pqds key 跑全链路
- **fixture 策略**：`tests/fixtures/bars_*.json` 保存真实响应快照，保证可复现

不强制 TDD，但核心库（indicators / stats）必须 100% 覆盖。

---

## 7. 依赖清单

```toml
httpx           # HTTP 客户端
pandas          # 数据处理
numpy           # 数值计算
statsmodels     # OLS / ADF / 协整
arch            # 高阶统计（可选，半衰期回归）
scipy           # 数学工具
matplotlib      # 绑图
pydantic        # 数据模型
pydantic-settings  # .env 配置
python-dotenv
orjson          # 快速 JSON
```

---

## 8. 后续版本（v0.2+）

- MCP server 包装（让 Cursor/Cline 也能用）
- 持仓跟踪 + 历史报告回看（SQLite 工作区）
- stats-arb（统计套利）
- 跟 power-quant/ 回测引擎集成
- PDF 报告导出
- 归因分析（Brinson/Fama）
