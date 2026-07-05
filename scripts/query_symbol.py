"""query-symbol — 名称 → 标的代码查询。

用法：
    uv run python scripts/query_symbol.py --name 茅台
    uv run python scripts/query_symbol.py --name 600519
    uv run python scripts/query_symbol.py --name 茅台 --type stock --limit 5
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from powerquant.client import PqdsClient
from powerquant.exceptions import PowerQuantError


def fuzzy_match(name: str, instruments: list[dict]) -> list[dict]:
    """模糊匹配：name 在 order_book_id / symbol / trading_code 中出现。

    pqds instruments schema 中 symbol 字段是中文名（如「贵州茅台」），
    order_book_id 是代码（如「600519.XSHG」），trading_code 是无后缀代码。
    """
    keyword = name.strip().lower()
    if not keyword:
        return instruments
    matches = []
    for inst in instruments:
        obi = str(inst.get("order_book_id", "")).lower()
        sym = str(inst.get("symbol", "")).lower()
        tc = str(inst.get("trading_code", "")).lower()
        if keyword in obi or keyword in sym or keyword in tc:
            matches.append(inst)
    return matches


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="查询标的代码（名称 → order_book_id）")
    p.add_argument("--name", required=True, help="标的名称或代码片段")
    p.add_argument("--type", default=None, help="过滤类型：stock / futures / fund / index")
    p.add_argument("--limit", type=int, default=20, help="最大返回数（默认 20）")
    p.add_argument("--base-url", default=None, help="覆盖 .env 中的 PQDS_BASE_URL")
    args = p.parse_args(argv)

    try:
        with PqdsClient() as client:
            # pqds 单次最多 1000，分页拉全量再客户端模糊匹配
            instruments = []
            skip = 0
            page = 1000
            while True:
                batch = client.list_instruments(type=args.type, skip=skip, limit=page)
                if not batch:
                    break
                instruments.extend(batch)
                if len(batch) < page:
                    break
                skip += page

        matches = fuzzy_match(args.name, instruments)[: args.limit]

        if not matches:
            print(f"未找到匹配 '{args.name}' 的标的", file=sys.stderr)
            print("提示：")
            print("  - 检查名称是否正确（支持中文/英文/代码片段）")
            print("  - 试试去掉 --type 限制")
            print("  - 联系运营方确认标的是否在数据库中")
            return 1

        print(f"找到 {len(matches)} 个匹配标的：")
        print()
        print(f"{'order_book_id':<20} {'名称':<14} {'交易所':<8} {'类型':<10}")
        print("-" * 60)
        for inst in matches:
            obi = inst.get("order_book_id", "")
            nm = inst.get("symbol", "") or inst.get("name", "")
            exch = inst.get("exchange", "")
            tp = inst.get("type", "")
            print(f"{obi:<20} {nm:<14} {exch:<8} {tp:<10}")

        return 0
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
