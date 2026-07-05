---
name: analyze-stock
description: >
  Use when the user asks to analyze a specific stock or futures contract for a
  quick read: "分析下 600519", "茅台怎么样", "螺纹钢主力技术面". Generates a
  4-panel chart (price+MA, MACD, RSI, volume) plus a Markdown report with
  momentum/volatility/signals.
---

# analyze-stock — 单股速读

## 何时触发

- 用户要"分析" / "看看" / "速读" 某个具体标的
- 用户给一个 order_book_id（如 600519.XSHG）或代码+交易所

## 前置：若用户只给了名称

如果用户只说"分析下茅台"，先调 `query-symbol` 解析到代码，再继续。

## 工作流

```bash
uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG
```

常用参数：
- `--symbol 600519` 或 `--symbol 600519.XSHG`（带后缀可省 `--exchange`）
- `--exchange XSHG|XSHE|SHFE|DCE|...`
- `--days 120`（默认 120 个交易日，约半年）
- `--adjust qfq`（前复权，默认；期货自动用 none）
- `--output output/2026-01-01/600519.XSHG/`（可指定输出目录）

## 输出

每只股票会生成：

```
output/{今天}/{symbol}.XSHG/
├── chart.png      # 4 面板图
└── report.md      # 速读报告
```

报告内容：
- 收益：当日 / 5日 / 20日
- 均线：MA5 / MA20 / MA60
- 动能：RSI(14), MACD 柱, Boll %B
- 波动：年化波动率
- 信号汇总：多头/空头排列、超买/超卖、突破/跌破

## 期货注意

期货合约用 `--adjust none`（默认即可），symbol 形如：
- `RB88.SHFE`（螺纹钢主力连续）
- `AU88.SHFE`（黄金主力连续）
- `IF88.CFFEX`（沪深 300 主力连续）

## 后续建议

输出报告后，可以建议用户：
- 看板块整体 → 调 `analyze-sector`
- 找同类对比 → 调 `screen-stocks`
- 配对套利 → 调 `pairs-cointegration` 或 `futures-arb`
