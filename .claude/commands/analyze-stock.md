---
description: 单股速读：4 面板图 + Markdown 速读报告
argument-hint: <代码或名称> [--days N]
---

分析单只标的：$1

使用 `analyze-stock` 技能，生成趋势/动能/风险四联图 + Markdown 速读。

工作流：
1. 如果用户只给名称，先调 `query-symbol` 解析代码
2. 调用：
```bash
uv run python scripts/analyze_stock.py --symbol "$1" --days ${2:-120}
```

参数解析：
- 支持 `600519` / `600519.XSHG` / `茅台`（名称需先 query）
- 可指定回看天数（默认 120）

输出在 `output/{今天}/{symbol}/` 下。
