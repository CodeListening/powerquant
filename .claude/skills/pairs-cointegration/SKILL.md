---
name: pairs-cointegration
description: >
  Use when the user asks about pairs trading, cointegration, or spread analysis
  between two stocks: "茅台和五粮液能不能做配对交易", "分析下 600519 和 000858
  的协整关系", "两只股票的价差平稳吗". Outputs hedge ratio, ADF p-value,
  half-life, and trade thresholds.
---

# pairs-cointegration — 协整套利

## 何时触发

- 用户问"两只股票是否协整" / "能不能做配对"
- 用户要计算对冲比率 β / 价差半衰期
- 用户问价差的合理波动范围

## 前置：解析标的

如果用户只给名称（"茅台 vs 五粮液"），先用 `query-symbol` 解析到代码。

## 工作流

```bash
uv run python scripts/pairs_cointegration.py \
  --y 600519.XSHG \
  --x 000858.XSHE \
  --days 365 \
  --threshold 2.0
```

参数：
- `--y` `--x` — 两个标的，必须带交易所后缀
- `--days 365` — 样本长度（默认 365 天）
- `--threshold 2.0` — Z-score 开仓阈值（±2σ）
- `--adjust qfq` — 前复权（默认，股票推荐）

## 输出

```
output/{今天}/pairs_{Y}_{X}/
├── spread.png    # 价差 + Z-score 双面板
└── report.md     # 完整分析
```

报告关键字段：
- **对冲比率 β** — 每 1 股 X 配多少股 Y
- **p-value** — ADF 检验，<0.05 表示协整
- **半衰期** — 价差回归均值的速度（天数）
- **交易阈值** — ±Nσ 对应的价差绝对值

## 判断标准

| 指标 | 良好 | 可疑 |
|------|------|------|
| p-value | < 0.05 | > 0.10 |
| 半衰期 | 5~20 天 | > 30 天 |
| β 稳定性 | 滚动 β 波动小 | 跨期漂移大 |

## 实操建议

- **同行业、相似市值**的配对最稳：茅台/五粮液、工行/建行
- **跨市场配对**容易受汇率/制度影响，谨慎
- 半衰期 > 30 天的，持有期长，资金成本高
- 即使协整，也设最大持有期（如 3 倍半衰期）止损

## 风险提示

协整是基于"历史关系稳定"的假设。重大事件（拆股、并购、退市预期）会打破协整。
建议定期（每月）重新跑一次确认关系还在。
