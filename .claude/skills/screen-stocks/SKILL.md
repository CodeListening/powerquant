---
name: screen-stocks
description: >
  Use when the user asks to screen / filter the whole market by quantitative
  criteria: "找近期涨幅大且量能放大的股票", "筛 20 日波动率低于 30% 的",
  "全市场谁最强". Returns a ranked list of stocks matching the criteria.
---

# screen-stocks — 多股排查

## 何时触发

- 用户要"筛选" / "扫描"全市场或某类标的
- 用户给出一组量化条件：涨幅、量能、波动率、回撤
- 用户问"哪些股票最近最强"

## 工作流

### 简单用法：直接看 Top 涨幅

```bash
uv run python scripts/screen_stocks.py --type stock --days 60 --top 30
```

### 带筛选条件

```bash
uv run python scripts/screen_stocks.py \
  --type stock \
  --days 60 \
  --min-volume 10000000 \
  --min-return 0.05 \
  --max-volatility 0.40 \
  --top 20 \
  --rank-by ret_20d
```

参数说明：

| 参数 | 含义 |
|------|------|
| `--type` | stock / futures / fund / index |
| `--days` | 回看天数（默认 60） |
| `--limit` | 扫描的最大标的数（默认 200，全市场需调大） |
| `--top` | 结果保留前 N（默认 20） |
| `--min-volume` | 20 日均量下限（如 1e7） |
| `--min-return` | 20 日涨幅下限（如 0.05 = 5%） |
| `--max-return` | 20 日涨幅上限 |
| `--max-volatility` | 20 日年化波动率上限 |
| `--max-drawdown` | 20 日最大回撤下限（负数） |
| `--rank-by` | ret_5d / ret_20d / vol_20d / avg_volume_20d |

## 输出

```
output/{今天}/screen_{rank_by}/
├── rank.png     # 排名横向柱状图
└── report.md    # 包含筛选条件 + Top 结果表格
```

## 性能提示

- `--limit 200` 扫描约 30~60 秒（每个标的一次 API 调用）
- 全市场扫描（4000+ 股票）建议 `--limit 5000`，但需 5-10 分钟
- 限流时会自动等待，无需干预
