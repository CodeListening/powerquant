"""futures-arb — 期货品种套利：跨期/跨品种价差 + 历史分位 + Z-score。

支持两种模式：
    跨期：futures_arb --mode spread --y RB88 --x RB99 --exchange SHFE
    跨品种：futures_arb --mode cross --y RB88 --y-exchange SHFE --x AU88 --x-exchange SHFE

用法：
    uv run python scripts/futures_arb.py --y RB88 --x RB99 --exchange SHFE --days 120
    uv run python scripts/futures_arb.py --y RB88.SHFE --x AU88.SHFE --days 90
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
from powerquant.plotting import spread_chart
from powerquant.report import Report, save_report, symbol_output_dir
from powerquant.stats import zscore as calc_zscore, percentile_score


def parse_arg(s: str) -> tuple[str, str]:
    if "." not in s:
        raise ValueError(f"标的 {s} 缺少交易所后缀（如 RB88.SHFE）")
    sym, exch = s.split(".", 1)
    return sym, exch.upper()


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="期货品种套利：价差 + 历史分位 + Z-score")
    p.add_argument("--y", required=True, help="标的 Y（如 RB88 或 RB88.SHFE）")
    p.add_argument("--x", required=True, help="标的 X")
    p.add_argument("--exchange", default=None, help="共同交易所（仅当 y/x 都未带后缀时使用）")
    p.add_argument("--y-exchange", default=None, help="Y 的交易所（覆盖 --exchange）")
    p.add_argument("--x-exchange", default=None, help="X 的交易所（覆盖 --exchange）")
    p.add_argument("--days", type=int, default=120, help="回看天数（默认 120）")
    p.add_argument("--threshold", type=float, default=2.0, help="Z-score 阈值（默认 ±2）")
    p.add_argument(
        "--mode",
        default="auto",
        choices=["auto", "spread", "ratio"],
        help="价差类型：spread=Y-X, ratio=Y/X（auto 按同品种选 spread）",
    )
    p.add_argument("--output", default=None, help="输出目录")
    args = p.parse_args(argv)

    # 解析交易所
    if "." in args.y:
        y_sym, y_exch_default = parse_arg(args.y)
    else:
        if not args.exchange:
            raise ValueError("当 --y 不带后缀时必须提供 --exchange 或 --y-exchange")
        y_sym, y_exch_default = args.y, args.exchange
    y_exch = args.y_exchange or y_exch_default

    if "." in args.x:
        x_sym, x_exch_default = parse_arg(args.x)
    else:
        if not args.exchange:
            raise ValueError("当 --x 不带后缀时必须提供 --exchange 或 --x-exchange")
        x_sym, x_exch_default = args.x, args.exchange
    x_exch = args.x_exchange or x_exch_default

    end = date.today()
    start = end - timedelta(days=args.days * 2)

    try:
        with PqdsClient() as client:
            df_y = client.get_bars(y_sym, y_exch, start, end, adjust="none")
            df_x = client.get_bars(x_sym, x_exch, start, end, adjust="none")
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2

    if df_y.empty or df_x.empty:
        print(f"❌ 数据为空：{args.y} 或 {args.x}", file=sys.stderr)
        return 1

    aligned = pd.concat(
        [df_y["close"].rename("y"), df_x["close"].rename("x")],
        axis=1,
        join="inner",
    ).dropna()
    aligned = aligned.tail(args.days)

    if len(aligned) < 20:
        print(f"❌ 对齐后仅 {len(aligned)} 行，至少需要 20", file=sys.stderr)
        return 1

    # 决定价差类型
    same_product = y_sym.rstrip("0123456789") == x_sym.rstrip("0123456789")
    mode = args.mode
    if mode == "auto":
        mode = "spread" if same_product else "ratio"

    if mode == "spread":
        edge = aligned["y"] - aligned["x"]
        label = f"{y_sym}.{y_exch} − {x_sym}.{x_exch}"
    else:
        edge = aligned["y"] / aligned["x"]
        label = f"{y_sym}.{y_exch} / {x_sym}.{x_exch}"

    z_s = calc_zscore(edge, window=60) if len(edge) >= 60 else calc_zscore(edge)
    last_edge = float(edge.iloc[-1])
    last_z = float(z_s.iloc[-1]) if not z_s.empty else 0.0
    pct = percentile_score(last_edge, edge)

    out_dir = Path(args.output) if args.output else symbol_output_dir(f"futures_{y_sym}_{x_sym}")
    out_dir.mkdir(parents=True, exist_ok=True)

    chart = spread_chart(
        edge,
        z_s,
        title=f"价差：{label}",
        output_path=out_dir / "spread.png",
        upper=args.threshold,
        lower=-args.threshold,
    )

    # 信号
    if last_z > args.threshold:
        signal = f"Z={last_z:+.2f} 高位（历史分位 {pct:.0f}%）→ 价差偏高，可做空 Y / 做多 X"
    elif last_z < -args.threshold:
        signal = f"Z={last_z:+.2f} 低位（历史分位 {pct:.0f}%）→ 价差偏低，可做多 Y / 做空 X"
    else:
        signal = f"Z={last_z:+.2f}（历史分位 {pct:.0f}%）→ 区间内，观望"

    rep = Report(
        title=f"期货套利：{label}",
        subtitle=f"模式：{mode} · 样本 {len(aligned)} · {aligned.index[0]} ~ {aligned.index[-1]}",
    )

    s1 = rep.section("价差概览")
    s1.add_kv("类型", mode)
    s1.add_kv("Y", f"{y_sym}.{y_exch}")
    s1.add_kv("X", f"{x_sym}.{x_exch}")
    s1.add_kv("同品种", "是" if same_product else "否")

    s2 = rep.section("最新状态")
    s2.add_kv("最新价差", f"{last_edge:.4f}")
    s2.add_kv("均值", f"{edge.mean():.4f}")
    s2.add_kv("标准差", f"{edge.std():.4f}")
    s2.add_kv("Z-score", f"{last_z:+.4f}")
    s2.add_kv("历史分位", f"{pct:.1f}%")

    s3 = rep.section("阈值（±{}σ）".format(args.threshold))
    s3.add_kv("上沿", f"{edge.mean() + args.threshold * edge.std():.4f}")
    s3.add_kv("下沿", f"{edge.mean() - args.threshold * edge.std():.4f}")

    s4 = rep.section("交易信号")
    s4.add(signal)

    if pct > 90 or pct < 10:
        s5 = rep.section("⚠️ 极端分位")
        s5.add(f"当前价差处于历史 {pct:.0f}% 分位，回归概率较高。")

    s6 = rep.section("图表")
    s6.add(f"![价差图]({chart.name})")

    md_path = save_report(rep, out_dir)

    print("✅ 期货套利分析完成：")
    print(f"  📊 图表：{chart}")
    print(f"  📄 报告：{md_path}")
    print()
    print(f"价差={last_edge:.4f}  Z={last_z:+.2f}  分位={pct:.0f}%")
    print(f"信号：{signal}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
