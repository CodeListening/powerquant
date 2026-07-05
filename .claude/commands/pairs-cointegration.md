---
description: 协整套利：双标的价差平稳性 + 半衰期 + 阈值
argument-hint: <Y> <X> [--days N]
---

协整套利分析：$1 vs $2

使用 `pairs-cointegration` 技能，检验两只股票的价差平稳性。

工作流：
1. 如果用户只给名称，先调 `query-symbol` 解析到代码
2. 调用：
```bash
uv run python scripts/pairs_cointegration.py \
  --y "$1" --x "$2" --days ${3:-365} --threshold 2.0
```

输出：
- 对冲比率 β、ADF p-value、半衰期
- ±2σ 交易阈值
- 当前价差的 Z-score 和信号

判断标准：
- p < 0.05 → 协整
- 半衰期 5~20 天 → 良好
- β 滚动稳定 → 配对有效

报告会自动提示风险（不协整 / 半衰期过长）。
