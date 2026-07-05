---
description: 多股排查：按指标筛选全市场
argument-hint: [--type stock] [--top N] [--min-return X]
---

筛选全市场：按用户给的量化条件过滤标的。

使用 `screen-stocks` 技能。先询问用户筛选标准（涨幅、量能、波动、回撤），
然后构造命令。

典型调用：
```bash
# Top 30 涨幅
uv run python scripts/screen_stocks.py --type stock --days 60 --top 30

# 自定义筛选
uv run python scripts/screen_stocks.py \
  --type stock --days 60 \
  --min-volume 10000000 \
  --min-return 0.05 \
  --max-volatility 0.40 \
  --top 20 --rank-by ret_20d
```

参数解释：
- `--type` — stock/futures/fund/index
- `--min-volume` / `--min-return` / `--max-volatility` / `--max-drawdown` — 筛选条件
- `--rank-by` — 排名字段

询问用户：
1. 类型（默认 stock）
2. 时间窗口（默认 60 日）
3. 筛选条件（涨幅范围、量能下限、波动上限）
4. 排名依据和 Top N
