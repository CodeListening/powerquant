"""PowerQuant 命令行入口。

提供基础命令：
    powerquant ping              — 测试 pqds 可达性
    powerquant version           — 显示版本
    powerquant info <symbol>     — 显示标的信息
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from powerquant import __version__
from powerquant.client import PqdsClient
from powerquant.exceptions import PowerQuantError


def cmd_ping(args: argparse.Namespace) -> int:
    try:
        with PqdsClient() as client:
            info = client.ping()
        print("✅ pqds 可达")
        for k, v in info.items():
            print(f"  {k}: {v}")
        return 0
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2


def cmd_version(args: argparse.Namespace) -> int:
    print(f"PowerQuant v{__version__}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    try:
        with PqdsClient() as client:
            inst = client.get_instrument(args.symbol)
        for k, v in inst.items():
            print(f"  {k}: {v}")
        return 0
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="powerquant",
        description="PowerQuant — Claude Code 投资分析技能包 CLI",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("ping", help="测试 pqds 可达性")
    sp.set_defaults(func=cmd_ping)

    sp = sub.add_parser("version", help="显示版本")
    sp.set_defaults(func=cmd_version)

    sp = sub.add_parser("info", help="查看标的信息")
    sp.add_argument("symbol", help="order_book_id，如 600519.XSHG")
    sp.set_defaults(func=cmd_info)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
