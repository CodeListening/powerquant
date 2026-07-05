---
name: analyze-sector
description: >
  Use when the user asks to scan a sector/board for cross-stock comparison and
  leader identification: "看看白酒板块", "银行股谁最强", "新能源板块扫描".
  Outputs ranking charts (5d / 20d) and a comparison table.
---

# analyze-sector — 板块扫描

## 何时触发

- 用户提到一个"板块"或"行业"：白酒、银行、新能源、医药、半导体、消费...
- 用户要横向对比同行业多只股票
- 用户问"XX 板块龙头是谁"

## 工作流

```bash
uv run python scripts/analyze_sector.py --sector 白酒
```

参数：
- `--sector 白酒` — 板块名称（必填）
- `--days 60` — 回看天数（默认 60）
- `--adjust qfq` — 复权（默认前复权）

## 当前支持的板块

数据来自 `src/powerquant/data/sectors.csv`，目前包含：
- 白酒、银行、新能源、医药、半导体、消费

如果想加新板块，编辑 CSV 增加行即可。

## 输出

```
output/{今天}/sector_{板块名}/
├── rank_5d.png    # 近 5 日涨幅排名
├── rank_20d.png   # 近 20 日涨幅排名
└── report.md      # 对比报告
```

报告内容：
- 龙头识别（5日最强 / 20日最强）
- 横向对比表（最新价、5日、20日、20日波动）
- 板块整体（平均涨幅、涨跌比）

## 数据缺失处理

如果某只成分股数据不足（如停牌、新股），会在报告末尾"跳过的标的"章节列出。
