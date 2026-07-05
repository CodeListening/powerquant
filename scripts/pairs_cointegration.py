"""pairs-cointegration — 协整套利：双标的价差平稳性 + 半衰期 + 阈值。

用法：
    uv run python scripts/pairs_cointegration.py --y 600519.XSHG --x 000858.XSHE
    uv run python scripts/pairs_cointegration.py --y 600519.XSHG --x 000858.XSHE --days 365 --threshold 2.0
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

import pandas as pd

from powerquant.client import PqdsClient
from powerquant.exceptions import PowerQuantError, ComputeError
from powerquant.plotting import spread_chart
from powerquant.report import Report, save_report, symbol_output_dir
from powerquant.stats import cointegration_test, zscore as calc_zscore, spread as calc_spread, bollinger_threshold


def parse_pair(s: str) -> tuple[str, str]:
    if "." not in s:
        raise ValueError(f"标的 {s} 缺少交易所后缀（如 600519.XSHG）")
    sym, exch = s.split(".", 1)
    return sym, exch.upper()


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="协整套利分析：价差平稳性 + 半衰期 + 阈值")
    p.add_argument("--y", required=True, help="标的 Y（如 600519.XSHG）")
    p.add_argument("--x", required=True, help="标的 X（如 000858.XSHE）")
    p.add_argument("--days", type=int, default=365, help="回看天数（默认 365）")
    p.add_argument("--threshold", type=float, default=2.0, help="Z-score 开仓阈值（默认 ±2σ）")
    p.add_argument("--adjust", default="qfq", choices=["none", "pre", "post", "qfq"])
    p.add_argument("--output", default=None, help="输出目录")
    args = p.parse_args(argv)

    y_sym, y_exch = parse_pair(args.y)
    x_sym, x_exch = parse_pair(args.x)
    adjust = "pre" if args.adjust == "qfq" else args.adjust

    end = date.today()
    start = end - timedelta(days=args.days * 2)

    try:
        with PqdsClient() as client:
            df_y = client.get_bars(y_sym, y_exch, start, end, adjust=adjust)
            df_x = client.get_bars(x_sym, x_exch, start, end, adjust=adjust)
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2

    if df_y.empty or df_x.empty:
        print(f"❌ 数据为空：{args.y} or {args.x}", file=sys.stderr)
        return 1

    aligned = pd.concat(
        [df_y["close"].rename("y"), df_x["close"].rename("x")],
        axis=1,
        join="inner",
    ).dropna()
    aligned = aligned.tail(args.days)

    if len(aligned) < 60:
        print(
            f"❌ 对齐后仅 {len(aligned)} 行，至少需要 60。建议扩大时间范围。",
            file=sys.stderr,
        )
        return 1

    try:
        result = cointegration_test(aligned["y"], aligned["x"])
    except ComputeError as e:
        print(f"❌ 协整检验失败：{e}", file=sys.stderr)
        return 1

    spread_s = calc_spread(aligned["y"], aligned["x"], result.hedge_ratio, result.intercept)
    z_s = calc_zscore(spread_s, window=60)

    out_dir = Path(args.output) if args.output else symbol_output_dir(f"pairs_{y_sym}_{x_sym}")
    out_dir.mkdir(parents=True, exist_ok=True)

    upper_thresh, mid, lower_thresh = bollinger_threshold(spread_s, window=60, num_std=args.threshold)

    chart = spread_chart(
        spread_s,
        z_s,
        title=f"价差：{args.y} − {result.hedge_ratio:.3f}×{args.x}",
        output_path=out_dir / "spread.png",
        upper=args.threshold,
        lower=-args.threshold,
    )

    # 交易信号
    last_z = float(z_s.iloc[-1])
    if last_z > args.threshold:
        signal = f"Z={last_z:+.2f} 超买 → 建议做空价差（卖 Y，买 {result.hedge_ratio:.2f} X）"
    elif last_z < -args.threshold:
        signal = f"Z={last_z:+.2f} 超卖 → 建议做多价差（买 Y，卖 {result.hedge_ratio:.2f} X）"
    else:
        signal = f"Z={last_z:+.2f} 区间内 → 无交易信号，等待突破 ±{args.threshold}"

    rep = Report(
        title=f"协整套利：{args.y} ↔ {args.x}",
        subtitle=f"样本 {result.n_obs} · 期间 {aligned.index[0]} ~ {aligned.index[-1]}",
    )

    s1 = rep.section("协整关系")
    s1.add_kv("对冲比率 β", f"{result.hedge_ratio:.4f}")
    s1.add_kv("截距 α", f"{result.intercept:.4f}")
    s1.add_kv("ADF 统计量", f"{result.adf_stat:.4f}")
    s1.add_kv("p-value", f"{result.p_value:.4f}")
    s1.add_kv("是否协整", "✅ 是（p<0.05）" if result.is_cointegrated else "❌ 否（p≥0.05）")
    if result.half_life is not None:
        s1.add_kv("半衰期", f"{result.half_life:.1f} 天")
    else:
        s1.add_kv("半衰期", "无法估计（残差不收敛）")

    s2 = rep.section("价差统计")
    s2.add_kv("均值", f"{spread_s.mean():.4f}")
    s2.add_kv("标准差", f"{spread_s.std():.4f}")
    s2.add_kv("最新价差", f"{spread_s.iloc[-1]:.4f}")
    s2.add_kv("最新 Z-score", f"{last_z:+.4f}")

    s3 = rep.section("交易阈值")
    s3.add_kv("开仓上限 (+{}σ)", f"{upper_thresh:.4f}")
    s3.add_kv("中心线", f"{mid:.4f}")
    s3.add_kv("开仓下限 (−{}σ)", f"{lower_thresh:.4f}")

    s4 = rep.section("当前信号")
    s4.add(signal)

    if not result.is_cointegrated:
        s5 = rep.section("⚠️ 风险提示")
        s5.add("价差序列不平稳（未通过协整检验），套利风险较大。")
        s5.add("建议：")
        s5.add("- 检查样本期是否覆盖了结构性变化（如拆股、并购）")
        s5.add("- 尝试扩大时间范围（--days 730）")
        s5.add("- 改用其他配对（同行业、相似市值更稳定）")

    if result.half_life is not None and result.half_life > 30:
        s6 = rep.section("⚠️ 半衰期偏长")
        s6.add(f"半衰期 {result.half_life:.0f} 天 > 30，价差回归缓慢，需较长持有期。")

    s7 = rep.section("图表")
    s7.add(f"![价差图]({chart.name})")

    md_path = save_report(rep, out_dir)

    print("✅ 协整分析完成：")
    print(f"  📊 图表：{chart}")
    print(f"  📄 报告：{md_path}")
    print()
    print(f"β={result.hedge_ratio:.4f}  p={result.p_value:.4f}  {'协整' if result.is_cointegrated else '不协整'}")
    if result.half_life:
        print(f"半衰期={result.half_life:.1f} 天")
    print(f"当前 Z={last_z:+.2f}")
    print(f"信号：{signal}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
