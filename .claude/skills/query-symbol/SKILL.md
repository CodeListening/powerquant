---
name: query-symbol
description: >
  Use when the user mentions a stock or futures contract by name (e.g. "茅台",
  "茅台股票", "比亚迪", "螺纹钢主力") and wants the order_book_id / symbol code.
  Also use when other analysis skills need to resolve a name to a code first.
  Returns matching instruments with code, name, exchange, type.
---

# query-symbol — 名称 → 代码查询

## 何时触发

- 用户提到股票/期货名称："看看茅台" "分析下比亚迪"
- 用户给出模糊代码："600519"（不带交易所后缀）
- 其他技能（analyze-stock / analyze-sector）需要先解析名称时

## 工作流

1. 调用查询脚本：

```bash
uv run python scripts/query_symbol.py --name "<用户提到的名称>"
```

可选参数：
- `--type stock|futures|fund|index` — 限定类型
- `--limit 5` — 减少返回数

2. 把返回结果展示给用户，让用户确认要分析的具体代码

## 输出格式

```
找到 3 个匹配标的：

代码             名称         交易所   类型
--------------------------------------------------
600519.XSHG      贵州茅台     XSHG     stock
600519.XSHG      茅台股份     XSHG     stock
000858.XSHE      五粮液       XSHE     stock
```

## 注意

- 数据来源是 pqds 的 `/instruments` 接口，仅返回数据库中存在的标的
- 如果未找到，建议用户：
  - 检查名称拼写
  - 试试去掉 `--type` 限制
  - 联系运营方确认标的是否入库
