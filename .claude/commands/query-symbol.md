---
description: 名称 → 标的代码（如 "茅台" → 600519.XSHG）
argument-hint: <名称>
---

查询标的代码：$1

使用 `query-symbol` 技能，从 pqds 数据库中模糊匹配名称。

调用：
```bash
uv run python scripts/query_symbol.py --name "$1"
```

如果用户没给具体名称，询问他想查什么。
