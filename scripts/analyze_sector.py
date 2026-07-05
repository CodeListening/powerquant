"""analyze-sector — 板块扫描：横向对比 + 龙头识别 + 强弱排名。

用法：
    uv run python scripts/analyze_sector.py --sector 白酒
    uv run python scripts/analyze_sector.py --sector 银行 --days 30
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

SECTORS_CSV = Path(__file__).parent.parent / "src" / "powerquant" / "data" / "sectors.csv"


def load_sector(name: str) -> list[dict]:
    """从内置 CSV 加载板块成分股。"""
    if not SECTORS_CSV.exists():
        raise FileNotFoundError(f"板块数据文件不存在：{SECTORS_CSV}")
    # symbol 列强制字符串，避免 pandas 把 000858 推断成 int64 丢前导 0
    df = pd.read_csv(SECTORS_CSV, dtype={"symbol": str})
    df["sector_name"] = df["sector_name"].str.strip()
    df["symbol"] = df["symbol"].str.strip()
    matched = df[df["sector_name"] == name.strip()]
    if matched.empty:
        available = df["sector_name"].unique().tolist()
        raise ValueError(f"板块 '{name}' 未找到。可用板块：{', '.join(available)}")
    return matched.to_dict("records")


def compute_strength(df: pd.DataFrame) -> dict[str, float]:
    """计算个股多维度强度。"""
    close = df["close"]
    return {
        "ret_5d": float(close.pct_change(5).iloc[-1]) if len(close) >= 6 else 0.0,
        "ret_20d": float(close.pct_change(20).iloc[-1]) if len(close) >= 21 else 0.0,
        "vol_20d": float(close.pct_change().rolling(20).std().iloc[-1] * (252**0.5)) if len(close) >= 20 else 0.0,
        "last": float(close.iloc[-1]),
    }


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="板块扫描：横向对比 + 龙头识别")
    p.add_argument("--sector", required=True, help="板块名称（如 白酒、银行）")
    p.add_argument("--days", type=int, default=60, help="回看天数（默认 60）")
    p.add_argument("--adjust", default="qfq", choices=["none", "pre", "post", "qfq"])
    p.add_argument("--output", default=None, help="输出目录")
    args = p.parse_args(argv)

    adjust = "pre" if args.adjust == "qfq" else args.adjust

    try:
        members = load_sector(args.sector)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    end = date.today()
    start = end - timedelta(days=args.days * 2)

    results: list[dict] = []
    errors: list[str] = []

    try:
        with PqdsClient() as client:
            for m in members:
                sym = m["symbol"]
                exch = m["exchange"]
                name = m["name"]
                try:
                    df = client.get_bars(sym, exch, start, end, adjust=adjust)
                    if df.empty or len(df) < 5:
                        errors.append(f"{sym}.{exch} 数据不足")
                        continue
                    metrics = compute_strength(df)
                    results.append(
                        {
                            "symbol": f"{sym}.{exch}",
                            "name": name,
                            **metrics,
                        }
                    )
                except PowerQuantError as e:
                    errors.append(f"{sym}.{exch}: {e}")
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2

    if not results:
        print(f"❌ 板块 '{args.sector}' 无有效数据", file=sys.stderr)
        return 1

    # 排名
    by_5d = sorted(results, key=lambda r: r["ret_5d"], reverse=True)
    by_20d = sorted(results, key=lambda r: r["ret_20d"], reverse=True)

    out_dir = Path(args.output) if args.output else symbol_output_dir(f"sector_{args.sector}")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 图表
    chart_5d = rank_barh(
        {f"{r['name']} ({r['symbol']})": r["ret_5d"] for r in results},
        title=f"{args.sector} · 近 5 日涨幅排名",
        output_path=out_dir / "rank_5d.png",
    )
    chart_20d = rank_barh(
        {f"{r['name']} ({r['symbol']})": r["ret_20d"] for r in results},
        title=f"{args.sector} · 近 20 日涨幅排名",
        output_path=out_dir / "rank_20d.png",
    )

    # 报告
    rep = Report(
        title=f"板块扫描：{args.sector}",
        subtitle=f"覆盖 {len(results)} 只成分股 · 回看 {args.days} 日",
    )

    s1 = rep.section("龙头识别")
    if by_5d:
        top = by_5d[0]
        s1.add_kv("近 5 日最强", f"{top['name']} ({top['symbol']}) {top['ret_5d']:+.2%}")
    if by_20d:
        top = by_20d[0]
        s1.add_kv("近 20 日最强", f"{top['name']} ({top['symbol']}) {top['ret_20d']:+.2%}")

    s2 = rep.section("横向对比（按 20 日涨幅降序）")
    headers = ["代码", "名称", "最新", "5日", "20日", "20日波动"]
    rows = []
    for r in by_20d:
        rows.append(
            [
                r["symbol"],
                r["name"],
                f"{r['last']:.2f}",
                f"{r['ret_5d']:+.2%}",
                f"{r['ret_20d']:+.2%}",
                f"{r['vol_20d']:.2%}",
            ]
        )
    s2.add_table(headers, rows)

    s3 = rep.section("板块整体")
    avg_5d = sum(r["ret_5d"] for r in results) / len(results)
    avg_20d = sum(r["ret_20d"] for r in results) / len(results)
    s3.add_kv("平均 5 日涨幅", f"{avg_5d:+.2%}")
    s3.add_kv("平均 20 日涨幅", f"{avg_20d:+.2%}")
    up_5d = sum(1 for r in results if r["ret_5d"] > 0)
    up_20d = sum(1 for r in results if r["ret_20d"] > 0)
    s3.add_kv("5 日涨跌比", f"{up_5d}涨 / {len(results) - up_5d}跌")
    s3.add_kv("20 日涨跌比", f"{up_20d}涨 / {len(results) - up_20d}跌")

    s4 = rep.section("图表")
    s4.add(f"![5日排名]({chart_5d.name})")
    s4.add("")
    s4.add(f"![20日排名]({chart_20d.name})")

    if errors:
        s5 = rep.section("跳过的标的")
        for e in errors:
            s5.add(f"- {e}")

    md_path = save_report(rep, out_dir)

    print("✅ 板块扫描完成：")
    print(f"  📊 图表：{chart_5d}")
    print(f"  📊 图表：{chart_20d}")
    print(f"  📄 报告：{md_path}")
    print()
    if by_20d:
        top = by_20d[0]
        print(f"龙头（20日）：{top['name']} ({top['symbol']}) {top['ret_20d']:+.2%}")
    print(f"板块平均 20 日：{avg_20d:+.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
