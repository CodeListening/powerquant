"""技术指标计算。

所有函数接受 pd.DataFrame（至少含 close 列）或 pd.Series，
返回 pd.Series / pd.DataFrame，index 与输入对齐。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ma(close: pd.Series, window: int = 20) -> pd.Series:
    """简单移动平均。"""
    if window < 1:
        raise ValueError(f"window 必须 >= 1，收到 {window}")
    return close.rolling(window=window, min_periods=window).mean()


def ema(close: pd.Series, window: int = 12) -> pd.Series:
    """指数移动平均。"""
    if window < 1:
        raise ValueError(f"window 必须 >= 1，收到 {window}")
    return close.ewm(span=window, adjust=False).mean()


def macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """MACD 指标，返回 DataFrame：dif, dea, hist。"""
    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    hist = (dif - dea) * 2.0  # 国内惯例 *2
    return pd.DataFrame({"dif": dif, "dea": dea, "hist": hist})


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """RSI（Wilder 平滑）。"""
    if window < 2:
        raise ValueError(f"window 必须 >= 2，收到 {window}")
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    # Wilder 平滑
    avg_gain = gain.ewm(alpha=1.0 / window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi_val = 100.0 - (100.0 / (1.0 + rs))
    rsi_val = rsi_val.fillna(100.0)  # avg_loss=0 时 RSI=100
    return rsi_val


def bollinger(
    close: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """布林带，返回 mid, upper, lower, bandwidth, %b。"""
    mid = close.rolling(window=window, min_periods=window).mean()
    std = close.rolling(window=window, min_periods=window).std(ddof=0)
    upper = mid + num_std * std
    lower = mid - num_std * std
    bandwidth = (upper - lower) / mid.replace(0, np.nan)
    pct_b = (close - lower) / (upper - lower).replace(0, np.nan)
    return pd.DataFrame({"mid": mid, "upper": upper, "lower": lower, "bandwidth": bandwidth, "pct_b": pct_b})


def atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    window: int = 14,
) -> pd.Series:
    """ATR（Average True Range）。"""
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / window, adjust=False).mean()


def returns(close: pd.Series, periods: int = 1) -> pd.Series:
    """简单收益率。"""
    return close.pct_change(periods=periods)


def log_returns(close: pd.Series, periods: int = 1) -> pd.Series:
    """对数收益率。"""
    return np.log(close / close.shift(periods))


def volatility(close: pd.Series, window: int = 20, annualize: bool = True) -> pd.Series:
    """收益率波动率（年化默认 252）。"""
    rts = log_returns(close)
    vol = rts.rolling(window=window, min_periods=window).std()
    if annualize:
        vol = vol * np.sqrt(252)
    return vol


def turnover(volume: pd.Series, total_shares: pd.Series | float) -> pd.Series:
    """换手率（百分比）。"""
    if isinstance(total_shares, (int, float)):
        return volume / total_shares * 100.0
    return volume / total_shares * 100.0
