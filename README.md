# PowerQuant

> Claude Code 投资分析技能包 — 给非专业用户的「AI 投资分析工作台」

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/uv-managed-green.svg)](https://docs.astral.sh/uv/)

PowerQuant 把 [pqds](https://gitee.com/power-quant/power-quant-data-server) 数据服务封装成 6 个 Claude Code 技能，让你在 Claude Code 里直接：

- 📊 **速读单股**：4 面板图 + 趋势/动能/风险信号
- 🏭 **扫描板块**：横向对比成分股，自动找龙头
- 🔍 **筛选全市场**：按涨幅/量能/波动/回撤过滤
- ⚖️ **协整套利**：双标的价差平稳性 + 半衰期 + 阈值
- 📈 **期货套利**：跨期/跨品种价差 + 历史分位 + Z-score
- 🔎 **代码查询**：名称 → 标的代码（茅台 → 600519.XSHG）

每个技能输出统一的 **Markdown 报告 + PNG 图表**，落到 `output/{date}/{symbol}/`。

---

## 🚀 快速开始

### 1. 安装

```bash
git clone https://gitee.com/power-quant/powerquant.git
cd powerquant
uv sync
```

详见 [INSTALL.md](docs/INSTALL.md)。

### 2. 配置 API key

```bash
cp .env.example .env
# 编辑 .env，填入 PQDS_API_KEY=pk_xxx
```

key 从服务运营方获取。

### 3. 注册技能到 Claude Code

```bash
./install.sh
```

### 4. 验证

```bash
uv run powerquant ping  # 测试 pqds 可达
```

---

## 🧰 使用（在 Claude Code 中）

启动 Claude Code 后，直接用自然语言：

```
> 分析下茅台
> 看看白酒板块谁最强
> 找近 20 日涨幅超 5% 且量能放大的股票
> 茅台和五粮液能做配对交易吗
> 螺纹钢主力和次主力价差分析
```

或用快捷命令：

```
/analyze-stock 茅台
/analyze-sector 白酒
/screen-stocks
/pairs-cointegration 600519.XSHG 000858.XSHE
/futures-arb RB88.SHFE RB99.SHFE
```

---

## 📁 目录结构

```
powerquant/
├── README.md
├── pyproject.toml + uv.lock
├── .env.example
├── install.sh
├── docs/
│   ├── SPEC.md          # 完整设计文档
│   ├── INSTALL.md       # 详细安装指引
│   └── SKILL-DEV.md     # 自定义技能开发指南
│
├── .claude/
│   ├── skills/          # 6 份 SKILL.md
│   └── commands/        # 6 份快捷命令
│
├── src/powerquant/      # Python 包
│   ├── config.py        # .env 配置
│   ├── client.py        # pqds HTTP 客户端
│   ├── indicators.py    # MA/MACD/RSI/Boll
│   ├── stats.py         # 协整/ADF/半衰期/Z-score
│   ├── plotting.py      # matplotlib 风格
│   ├── report.py        # Markdown 报告
│   ├── cli.py           # CLI 入口
│   └── data/sectors.csv # 板块成分股
│
├── scripts/             # 技能调用的入口脚本
│   ├── query_symbol.py
│   ├── analyze_stock.py
│   ├── analyze_sector.py
│   ├── screen_stocks.py
│   ├── pairs_cointegration.py
│   └── futures_arb.py
│
├── tests/
└── output/              # 运行结果（gitignore）
```

---

## 🧪 测试

```bash
uv run pytest
```

测试覆盖：
- `indicators.py`：MA/MACD/RSI/Boll 各函数边界
- `stats.py`：协整 / Z-score / 半衰期
- `client.py`：用 httpx MockTransport 模拟 pqds
- `config.py`：环境变量解析
- `report.py`：Markdown 渲染

---

## 🛠️ 自定义技能

参考 [docs/SKILL-DEV.md](docs/SKILL-DEV.md)。基本流程：

1. 在 `.claude/skills/my-skill/SKILL.md` 写触发条件 + 工作流
2. 在 `scripts/my_script.py` 写实现（可 `from powerquant import ...`）
3. 调用 `uv run python scripts/my_script.py`

---

## ❓ 常见问题

### API key 无效？

检查 `.env` 中的 `PQDS_API_KEY` 是否以 `pk_` 开头，未过期。如有疑问联系运营方。

### pqds 不可达？

```bash
uv run powerquant ping
```

会显示具体错误（连接失败 / 超时 / 401）。

### 限流（429）？

客户端自动读 `Retry-After` 重试。如果持续 429，可能是配额用完，联系运营方。

### 中文字体显示成方框？

PowerQuant 自动尝试 Microsoft YaHei → SimHei。如果都没有，安装任一字体：
- Windows：通常已内置 Microsoft YaHei
- Linux：`sudo apt install fonts-wqy-zenhei`
- macOS：内置 PingFang SC

---

## 📜 License

Proprietary — 仅供付费客户使用。

## 🔗 相关项目

- [pqds](https://gitee.com/power-quant/power-quant-data-server) — 数据服务后端
- [power-quant](https://gitee.com/power-quant/power-quant) — 量化研究 monorepo（回测引擎等）
