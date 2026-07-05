"""analyze-stock — 单股速读：4 面板图 + Markdown 速读报告。

用法：
    uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG
    uv run python scripts/analyze_stock.py --symbol 600519.XSHG  # 自动解析
    uv run python scripts/analyze_stock.py --symbol RB88 --exchange SHFE --days 180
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
from powerquant.indicators import ma, rsi, macd, bollinger, volatility, returns
from powerquant.plotting import four_panel_chart
from powerquant.report import Report, symbol_output_dir


def parse_symbol(symbol: str, exchange: str | None) -> tuple[str, str]:
    """支持 600519.XSHG 或分开传入。"""
    if exchange and "." not in symbol:
        return symbol, exchange
    if "." in symbol:
        s, e = symbol.split(".", 1)
        return s, e.upper()
    if not exchange:
        raise ValueError("必须提供 --exchange 或在 symbol 中用 600519.XSHG 格式")
    return symbol, exchange


def analyze(df: pd.DataFrame, symbol: str) -> dict:
    """计算速读指标。"""
    close = df["close"]
    last = float(close.iloc[-1])

    ret_1d = float(returns(close, 1).iloc[-1])
    ret_5d = float(returns(close, 5).iloc[-1])
    ret_20d = float(returns(close, 20).iloc[-1])

    ma5 = float(ma(close, 5).iloc[-1]) if len(close) >= 5 else float("nan")
    ma20 = float(ma(close, 20).iloc[-1]) if len(close) >= 20 else float("nan")
    ma60 = float(ma(close, 60).iloc[-1]) if len(close) >= 60 else float("nan")

    rsi_v = float(rsi(close, 14).iloc[-1]) if len(close) >= 14 else float("nan")
    vol = float(volatility(close, 20).iloc[-1]) if len(close) >= 20 else float("nan")

    m = macd(close)
    last_hist = float(m["hist"].iloc[-1])

    boll = bollinger(close, 20)
    pct_b = float(boll["pct_b"].iloc[-1]) if len(close) >= 20 else float("nan")

    # 信号判断
    signals = []
    if not pd.isna(ma5) and not pd.isna(ma20):
        if ma5 > ma20 and last > ma20:
            signals.append("短期均线上穿中期，多头排列")
        elif ma5 < ma20 and last < ma20:
            signals.append("短期均线下穿中期，空头排列")
    if not pd.isna(rsi_v):
        if rsi_v > 70:
            signals.append(f"RSI={rsi_v:.1f} 超买")
        elif rsi_v < 30:
            signals.append(f"RSI={rsi_v:.1f} 超卖")
    if not pd.isna(pct_b):
        if pct_b > 1.0:
            signals.append("突破布林上轨")
        elif pct_b < 0.0:
            signals.append("跌破布林下轨")
    if last_hist > 0:
        signals.append("MACD 红柱")
    else:
        signals.append("MACD 绿柱")

    return {
        "last": last,
        "ret_1d": ret_1d,
        "ret_5d": ret_5d,
        "ret_20d": ret_20d,
        "ma5": ma5,
        "ma20": ma20,
        "ma60": ma60,
        "rsi": rsi_v,
        "vol": vol,
        "macd_hist": last_hist,
        "pct_b": pct_b,
        "signals": signals,
        "n_bars": len(df),
    }


def build_report(symbol: str, exchange: str, df: pd.DataFrame, metrics: dict, chart_path: Path) -> Report:
    rep = Report(
        title=f"{symbol}.{exchange} 速读",
        subtitle=f"最近 {metrics['n_bars']} 个交易日",
        meta={
            "最新收盘": f"{metrics['last']:.2f}",
            "数据区间": f"{df.index[0]} ~ {df.index[-1]}",
        },
    )

    s1 = rep.section("收益")
    s1.add_kv("当日", metrics["ret_1d"], fmt="{:.2%}")
    s1.add_kv("近 5 日", metrics["ret_5d"], fmt="{:.2%}")
    s1.add_kv("近 20 日", metrics["ret_20d"], fmt="{:.2%}")

    s2 = rep.section("均线")
    if not pd.isna(metrics["ma5"]):
        s2.add_kv("MA5", metrics["ma5"], fmt="{:.2f}")
    if not pd.isna(metrics["ma20"]):
        s2.add_kv("MA20", metrics["ma20"], fmt="{:.2f}")
    if not pd.isna(metrics["ma60"]):
        s2.add_kv("MA60", metrics["ma60"], fmt="{:.2f}")

    s3 = rep.section("动能")
    if not pd.isna(metrics["rsi"]):
        s3.add_kv("RSI(14)", metrics["rsi"], fmt="{:.1f}")
    s3.add_kv("MACD 柱", metrics["macd_hist"], fmt="{:.4f}")
    if not pd.isna(metrics["pct_b"]):
        s3.add_kv("Boll %B", metrics["pct_b"], fmt="{:.2f}")

    s4 = rep.section("波动")
    if not pd.isna(metrics["vol"]):
        s4.add_kv("年化波动率", metrics["vol"], fmt="{:.2%}")

    s5 = rep.section("信号汇总")
    if metrics["signals"]:
        for sig in metrics["signals"]:
            s5.add(f"- {sig}")
    else:
        s5.add("_无显著信号_")

    s6 = rep.section("图表")
    s6.add(f"![4 面板图]({chart_path.name})")

    return rep


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="单股速读：4 面板图 + Markdown 报告")
    p.add_argument("--symbol", required=True, help="标的代码，如 600519 或 600519.XSHG")
    p.add_argument("--exchange", default=None, help="交易所（symbol 含 .XSHG 时可省）")
    p.add_argument("--days", type=int, default=120, help="回看天数（默认 120）")
    p.add_argument(
        "--adjust",
        default="qfq",
        choices=["none", "pre", "post", "qfq"],
        help="复权：none/pre/post/qfq（qfq 等价 pre）",
    )
    p.add_argument("--output", default=None, help="输出目录（默认 output/{date}/{symbol}/）")
    args = p.parse_args(argv)

    symbol, exchange = parse_symbol(args.symbol, args.exchange)
    adjust = "pre" if args.adjust == "qfq" else args.adjust

    end = date.today()
    start = end - timedelta(days=args.days * 2)  # 多取确保有足够交易日

    try:
        with PqdsClient() as client:
            df = client.get_bars(symbol, exchange, start, end, adjust=adjust)

        if df.empty:
            print(f"❌ {symbol}.{exchange} 无数据", file=sys.stderr)
            return 1

        df = df.tail(args.days).copy()
        if len(df) < 30:
            print(f"❌ 数据不足：仅 {len(df)} 行，至少需要 30", file=sys.stderr)
            return 1

        metrics = analyze(df, symbol)
        out_dir = Path(args.output) if args.output else symbol_output_dir(f"{symbol}.{exchange}")
        out_dir.mkdir(parents=True, exist_ok=True)

        chart_path = four_panel_chart(
            df,
            title=f"{symbol}.{exchange} · 最近 {len(df)} 日",
            output_path=out_dir / "chart.png",
        )

        rep = build_report(symbol, exchange, df, metrics, chart_path)
        from powerquant.report import save_report

        md_path = save_report(rep, out_dir)

        print("✅ 报告已生成：")
        print(f"  📊 图表：{chart_path}")
        print(f"  📄 速读：{md_path}")
        print()
        print(f"最新 {metrics['last']:.2f}（{metrics['ret_1d']:+.2%}）")
        if metrics["signals"]:
            print("信号：")
            for s in metrics["signals"]:
                print(f"  · {s}")
        return 0
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
