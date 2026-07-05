---
description: 期货品种套利：跨期/跨品种价差 + 历史分位 + Z-score
argument-hint: <Y> <X> [--days N]
---

期货套利分析：$1 vs $2

使用 `futures-arb` 技能，分析跨期或跨品种价差。

工作流：
1. 如果用户只给名称，先确认品种代码（如 螺纹钢 → RB）
2. 确定合约月份：主力 RB88、次主力 RB99、具体月份 RB2601
3. 调用：
```bash
uv run python scripts/futures_arb.py \
  --y "$1" --x "$2" --days ${3:-120} --threshold 2.0
```

参数：
- `--mode auto` — 同品种用 spread，跨品种用 ratio（默认）
- `--mode spread` — 强制 Y−X
- `--mode ratio` — 强制 Y/X（适合金银比）
- `--y-exchange` / `--x-exchange` — 跨交易所时分别指定

输出：
- 价差序列 + 历史分位
- Z-score + 交易阈值
- 当前信号（多/空/观望）
