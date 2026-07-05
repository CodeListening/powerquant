"""matplotlib 统一绘图风格。

中文字体：优先 Microsoft YaHei → SimHei → DejaVu Sans。
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 非交互后端，确保无头环境可用
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

# 全局风格设置
_THEME = {
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "grid.color": "#e5e7eb",
    "grid.linewidth": 0.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 10,
    "figure.dpi": 110,
}

# 颜色
COLOR_PRICE = "#1f77b4"
COLOR_MA5 = "#ff7f0e"
COLOR_MA20 = "#2ca02c"
COLOR_MA60 = "#d62728"
COLOR_UP = "#ef4444"  # 中国惯例：红涨
COLOR_DOWN = "#10b981"  # 绿跌
COLOR_MACD = "#3b82f6"
COLOR_RSI = "#8b5cf6"
COLOR_VOL = "#9ca3af"
COLOR_SPREAD = "#0ea5e9"
COLOR_THRESHOLD = "#f97316"


def _configure_chinese_font() -> str:
    """尝试设置中文字体，返回实际使用的字体名。"""
    candidates = [
        "Microsoft YaHei",
        "SimHei",
        "PingFang SC",
        "WenQuanYi Zen Hei",
        "Noto Sans CJK SC",
        "Source Han Sans CN",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in candidates:
        if name in available:
            matplotlib.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            matplotlib.rcParams["axes.unicode_minus"] = False
            return name
    matplotlib.rcParams["axes.unicode_minus"] = False
    return "DejaVu Sans"


def apply_theme() -> None:
    """应用 PowerQuant 全局绘图风格。"""
    _configure_chinese_font()
    matplotlib.rcParams.update(_THEME)


def _ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def four_panel_chart(
    df: pd.DataFrame,
    *,
    title: str = "",
    output_path: str | Path,
    ma_windows: tuple[int, ...] = (5, 20, 60),
    rsi_window: int = 14,
    show_volume: bool = True,
) -> Path:
    """绘制 4 面板图：价格+MA / MACD / RSI / 成交量。

    参数：
        df：K 线 DataFrame，需要 open/high/low/close/volume 列，index 为 datetime
        output_path：保存路径
    """
    from powerquant.indicators import macd as calc_macd, ma, rsi

    apply_theme()

    if "close" not in df.columns:
        raise ValueError("DataFrame 必须包含 close 列")
    if len(df) < 30:
        raise ValueError(f"数据过少（{len(df)} 行），至少需要 30 行绘制图表")

    close = df["close"]
    fig, axes = plt.subplots(
        4 if show_volume else 3,
        1,
        figsize=(12, 10),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1, 1, 1] if show_volume else [3, 1, 1]},
    )
    if not isinstance(axes, np.ndarray):
        axes = np.array([axes])

    # Panel 1: 价格 + MA
    ax1 = axes[0]
    ax1.plot(close.index, close.values, color=COLOR_PRICE, linewidth=1.5, label="收盘")
    ma_colors = [COLOR_MA5, COLOR_MA20, COLOR_MA60]
    for i, w in enumerate(ma_windows):
        if len(close) >= w:
            line = ma(close, w)
            ax1.plot(
                line.index,
                line.values,
                color=ma_colors[i % len(ma_colors)],
                linewidth=1.0,
                label=f"MA{w}",
                alpha=0.85,
            )
    ax1.set_title(title or "价格走势")
    ax1.legend(loc="upper left", framealpha=0.5)

    # Panel 2: MACD
    ax2 = axes[1]
    m = calc_macd(close)
    ax2.plot(m.index, m["dif"].values, color=COLOR_MACD, linewidth=1.0, label="DIF")
    ax2.plot(m.index, m["dea"].values, color="#f59e0b", linewidth=1.0, label="DEA")
    hist = m["hist"].values
    colors = [COLOR_UP if v >= 0 else COLOR_DOWN for v in hist]
    ax2.bar(m.index, hist, color=colors, width=1.0, alpha=0.6)
    ax2.axhline(0, color="#666", linewidth=0.5)
    ax2.set_title("MACD")
    ax2.legend(loc="upper left", framealpha=0.5)

    # Panel 3: RSI
    ax3 = axes[2]
    rsi_s = rsi(close, rsi_window)
    ax3.plot(rsi_s.index, rsi_s.values, color=COLOR_RSI, linewidth=1.0, label=f"RSI{rsi_window}")
    ax3.axhline(70, color=COLOR_DOWN, linewidth=0.6, linestyle="--", alpha=0.6)
    ax3.axhline(30, color=COLOR_UP, linewidth=0.6, linestyle="--", alpha=0.6)
    ax3.axhline(50, color="#999", linewidth=0.4, alpha=0.5)
    ax3.set_ylim(0, 100)
    ax3.set_title(f"RSI({rsi_window})")
    ax3.legend(loc="upper left", framealpha=0.5)

    # Panel 4: 成交量
    if show_volume and "volume" in df.columns:
        ax4 = axes[3]
        vol = df["volume"]
        ret = close.pct_change()
        colors = [COLOR_UP if r >= 0 else COLOR_DOWN for r in ret.fillna(0).values]
        ax4.bar(vol.index, vol.values, color=colors, width=1.0, alpha=0.6)
        ax4.set_title("成交量")

    fig.autofmt_xdate()
    fig.tight_layout()

    out = _ensure_dir(output_path)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def spread_chart(
    spread: pd.Series,
    zscore: pd.Series,
    *,
    title: str = "价差与 Z-score",
    output_path: str | Path,
    upper: float | None = None,
    lower: float | None = None,
) -> Path:
    """绘制价差图 + Z-score 图（双面板）。"""
    apply_theme()
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True, gridspec_kw={"height_ratios": [1, 1]})

    ax1 = axes[0]
    ax1.plot(spread.index, spread.values, color=COLOR_SPREAD, linewidth=1.2, label="价差")
    spread_mean = spread.mean()
    ax1.axhline(spread_mean, color="#666", linewidth=0.6, linestyle="--", label=f"均值 {spread_mean:.2f}")
    ax1.set_title(title)
    ax1.legend(loc="upper left", framealpha=0.5)
    ax1.set_ylabel("价差")

    ax2 = axes[1]
    ax2.plot(zscore.index, zscore.values, color="#7c3aed", linewidth=1.0, label="Z-score")
    ax2.axhline(0, color="#666", linewidth=0.6)
    if upper is None:
        upper = 2.0
    if lower is None:
        lower = -2.0
    ax2.axhline(upper, color=COLOR_THRESHOLD, linewidth=0.8, linestyle="--", label=f"+{upper}")
    ax2.axhline(lower, color=COLOR_UP, linewidth=0.8, linestyle="--", label=f"{lower}")
    ax2.axhspan(lower, upper, color="#e5e7eb", alpha=0.3)
    ax2.set_title("Z-score")
    ax2.legend(loc="upper left", framealpha=0.5)
    ax2.set_ylabel("σ")

    fig.autofmt_xdate()
    fig.tight_layout()

    out = _ensure_dir(output_path)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def rank_barh(
    data: dict[str, float],
    *,
    title: str = "排名",
    output_path: str | Path,
    color_positive: str = COLOR_UP,
    color_negative: str = COLOR_DOWN,
    top_n: int = 20,
) -> Path:
    """横向柱状图：用于板块/筛选结果排名。"""
    apply_theme()
    if not data:
        raise ValueError("data 不能为空")
    items = sorted(data.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
    names = [k for k, _ in reversed(items)]
    values = [v for _, v in reversed(items)]
    colors = [color_positive if v >= 0 else color_negative for v in values]

    fig, ax = plt.subplots(figsize=(10, max(4, len(items) * 0.35)))
    ax.barh(names, values, color=colors, alpha=0.85)
    ax.set_title(title)
    ax.axvline(0, color="#666", linewidth=0.6)
    fig.tight_layout()

    out = _ensure_dir(output_path)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out
