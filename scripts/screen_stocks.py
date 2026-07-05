"""screen-stocks — 多股排查：按指标筛选全市场。

用法：
    uv run python scripts/screen_stocks.py --top 50 --days 60
    uv run python scripts/screen_stocks.py --min-volume 1e7 --min-return 0.05
    uv run python scripts/screen_stocks.py --type stock --universe hs300
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

import pandas as pd

from powerquant.client import PqdsClient
from powerquant.exceptions import PowerQuantError
from powerquant.plotting import rank_barh
from powerquant.report import Report, save_report, symbol_output_dir


def compute_metrics(df: pd.DataFrame) -> dict:
    close = df["close"]
    return {
        "last": float(close.iloc[-1]),
        "ret_5d": float(close.pct_change(5).iloc[-1]) if len(close) >= 6 else float("nan"),
        "ret_20d": float(close.pct_change(20).iloc[-1]) if len(close) >= 21 else float("nan"),
        "vol_20d": float(close.pct_change().rolling(20).std().iloc[-1] * (252**0.5))
        if len(close) >= 20
        else float("nan"),
        "avg_volume_20d": float(df["volume"].rolling(20).mean().iloc[-1])
        if "volume" in df.columns and len(df) >= 20
        else float("nan"),
        "max_drawdown_20d": float((close.tail(20) / close.tail(20).cummax() - 1).min())
        if len(close) >= 20
        else float("nan"),
        "n_bars": len(df),
    }


def apply_filters(rows: list[dict], args) -> list[dict]:
    out = rows
    if args.min_volume is not None:
        out = [r for r in out if not pd.isna(r["avg_volume_20d"]) and r["avg_volume_20d"] >= args.min_volume]
    if args.min_return is not None:
        out = [r for r in out if not pd.isna(r["ret_20d"]) and r["ret_20d"] >= args.min_return]
    if args.max_return is not None:
        out = [r for r in out if not pd.isna(r["ret_20d"]) and r["ret_20d"] <= args.max_return]
    if args.max_volatility is not None:
        out = [r for r in out if not pd.isna(r["vol_20d"]) and r["vol_20d"] <= args.max_volatility]
    if args.max_drawdown is not None:
        # max_drawdown 是负数（如 -0.15），传入参数也是负数
        out = [r for r in out if not pd.isna(r["max_drawdown_20d"]) and r["max_drawdown_20d"] >= args.max_drawdown]
    return out


def rank_by(
    rows: list[dict],
    key: str,
    descending: bool = True,
    top: int | None = None,
) -> list[dict]:
    valid = [r for r in rows if not pd.isna(r.get(key, float("nan")))]
    sorted_rows = sorted(valid, key=lambda r: r[key], reverse=descending)
    if top:
        sorted_rows = sorted_rows[:top]
    return sorted_rows


def _format_rank_value(val: float, key: str) -> str:
    """ret_* 用百分比，其余（如均量）用千分位。"""
    if key.startswith("ret"):
        return f"{val:+.2%}"
    return f"{val:,.0f}"


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="多股排查：按指标筛选全市场")
    p.add_argument("--type", default="stock", help="标的类型（默认 stock）")
    p.add_argument("--days", type=int, default=60, help="回看天数（默认 60）")
    p.add_argument("--limit", type=int, default=200, help="扫描的最大标的数（默认 200）")
    p.add_argument("--top", type=int, default=20, help="结果保留前 N（默认 20）")
    p.add_argument("--min-volume", type=float, default=None, help="20 日均量下限")
    p.add_argument("--min-return", type=float, default=None, help="20 日涨幅下限（如 0.05）")
    p.add_argument("--max-return", type=float, default=None, help="20 日涨幅上限")
    p.add_argument("--max-volatility", type=float, default=None, help="20 日年化波动率上限")
    p.add_argument("--max-drawdown", type=float, default=None, help="20 日最大回撤下限（负数，如 -0.10）")
    p.add_argument(
        "--rank-by", default="ret_20d", choices=["ret_5d", "ret_20d", "vol_20d", "avg_volume_20d"], help="排名字段"
    )
    p.add_argument("--ascending", action="store_true", help="升序排名（适合超跌/回撤场景：值越小越靠前）")
    p.add_argument("--output", default=None, help="输出目录")
    args = p.parse_args(argv)

    end = date.today()
    start = end - timedelta(days=args.days * 2)

    try:
        with PqdsClient() as client:
            instruments = client.list_instruments(type=args.type, skip=0, limit=args.limit)
            if not instruments:
                print(f"❌ 未找到类型为 '{args.type}' 的标的", file=sys.stderr)
                return 1

            results: list[dict] = []
            for i, inst in enumerate(instruments, 1):
                # pqds schema：order_book_id='600519.XSHG', symbol='贵州茅台', exchange='XSHG'
                obi = inst.get("order_book_id", "")
                if "." in obi:
                    sym, exch = obi.split(".", 1)
                else:
                    sym, exch = obi, inst.get("exchange", "")
                name = inst.get("symbol", "") or inst.get("name", "")
                if not sym or not exch:
                    continue
                try:
                    df = client.get_bars(sym, exch, start, end, adjust="pre")
                    if df.empty or len(df) < 5:
                        continue
                    m = compute_metrics(df)
                    results.append(
                        {
                            "symbol": f"{sym}.{exch}",
                            "name": name,
                            **m,
                        }
                    )
                except PowerQuantError:
                    pass  # 静默跳过
                if i % 50 == 0:
                    print(f"  已扫描 {i}/{len(instruments)}...", file=sys.stderr)
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2

    if not results:
        print("❌ 无有效数据", file=sys.stderr)
        return 1

    filtered = apply_filters(results, args)
    ranked = rank_by(filtered, args.rank_by, descending=not args.ascending, top=args.top)

    out_dir = Path(args.output) if args.output else symbol_output_dir(f"screen_{args.rank_by}")
    out_dir.mkdir(parents=True, exist_ok=True)

    chart = rank_barh(
        {f"{r['name']} ({r['symbol']})": r[args.rank_by] for r in ranked},
        title=f"筛选结果 · 按 {args.rank_by} 排名 · Top {len(ranked)}",
        output_path=out_dir / "rank.png",
    )

    rep = Report(
        title="多股排查",
        subtitle=f"扫描 {len(results)} · 通过筛选 {len(filtered)} · 展示 {len(ranked)}",
    )

    s1 = rep.section("筛选条件")
    s1.add_kv("类型", args.type)
    s1.add_kv("回看天数", args.days)
    if args.min_volume is not None:
        s1.add_kv("20日均量 ≥", f"{args.min_volume:,.0f}")
    if args.min_return is not None:
        s1.add_kv("20日涨幅 ≥", f"{args.min_return:.2%}")
    if args.max_return is not None:
        s1.add_kv("20日涨幅 ≤", f"{args.max_return:.2%}")
    if args.max_volatility is not None:
        s1.add_kv("20日波动 ≤", f"{args.max_volatility:.2%}")
    if args.max_drawdown is not None:
        s1.add_kv("20日回撤 ≥", f"{args.max_drawdown:.2%}")

    order_label = "升序" if args.ascending else "降序"
    s2 = rep.section(f"Top {len(ranked)} 结果（按 {args.rank_by} {order_label}）")
    headers = ["代码", "名称", "最新", "5日", "20日", "波动", "20日均量"]
    rows = []
    for r in ranked:
        rows.append(
            [
                r["symbol"],
                r["name"],
                f"{r['last']:.2f}",
                f"{r['ret_5d']:+.2%}",
                f"{r['ret_20d']:+.2%}",
                f"{r['vol_20d']:.2%}",
                f"{r['avg_volume_20d']:,.0f}",
            ]
        )
    s2.add_table(headers, rows)

    s3 = rep.section("图表")
    s3.add(f"![排名]({chart.name})")

    md_path = save_report(rep, out_dir)

    print("✅ 筛选完成：")
    print(f"  扫描 {len(results)} 只 → 通过 {len(filtered)} → 展示 {len(ranked)}")
    print(f"  📊 图表：{chart}")
    print(f"  📄 报告：{md_path}")
    if ranked:
        top = ranked[0]
        print(
            f"  Top1：{top['name']} ({top['symbol']}) {args.rank_by}={_format_rank_value(top[args.rank_by], args.rank_by)}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
