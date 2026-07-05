---
description: 板块扫描：多股横向对比 + 龙头识别
argument-hint: <板块名> [--days N]
---

扫描板块：$1

使用 `analyze-sector` 技能，横向对比成分股，找龙头。

调用：
```bash
uv run python scripts/analyze_sector.py --sector "$1" --days ${2:-60}
```

支持的板块（来自 `src/powerquant/data/sectors.csv`）：
白酒、银行、新能源、医药、半导体、消费

如果用户要的板块不在列表里，告知用户当前支持范围，或建议编辑 CSV 增加自定义板块。
