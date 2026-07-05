"""indicators 单元测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from powerquant.indicators import (
    ma,
    ema,
    macd,
    rsi,
    bollinger,
    atr,
    returns,
    log_returns,
    volatility,
)


def test_ma_basic():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    result = ma(s, 3)
    assert np.isnan(result.iloc[0])
    assert np.isnan(result.iloc[1])
    assert result.iloc[2] == pytest.approx(2.0)
    assert result.iloc[3] == pytest.approx(3.0)
    assert result.iloc[4] == pytest.approx(4.0)


def test_ma_window_too_small():
    with pytest.raises(ValueError):
        ma(pd.Series([1, 2, 3]), 0)


def test_ema_basic():
    s = pd.Series([10, 20, 30, 40, 50], dtype=float)
    result = ema(s, 3)
    assert len(result) == len(s)
    # EMA 应该单调递增（输入递增）
    assert result.is_monotonic_increasing


def test_macd_returns_three_columns():
    s = pd.Series(np.random.default_rng(1).normal(100, 1, 50), dtype=float)
    m = macd(s)
    assert set(m.columns) == {"dif", "dea", "hist"}
    assert len(m) == 50


def test_rsi_range_0_100():
    rng = np.random.default_rng(2)
    s = pd.Series(100 + rng.normal(0, 1, 100).cumsum(), dtype=float)
    r = rsi(s, 14)
    valid = r.dropna()
    assert (valid >= 0).all() and (valid <= 100).all()


def test_rsi_window_too_small():
    with pytest.raises(ValueError):
        rsi(pd.Series([1, 2, 3]), 1)


def test_bollinger_columns():
    s = pd.Series(np.random.default_rng(3).normal(100, 2, 50), dtype=float)
    b = bollinger(s, 20, 2.0)
    assert set(b.columns) == {"mid", "upper", "lower", "bandwidth", "pct_b"}
    # 上轨应高于中轨，中轨高于下轨
    valid = b.dropna()
    assert (valid["upper"] >= valid["mid"]).all()
    assert (valid["mid"] >= valid["lower"]).all()


def test_atr_positive():
    rng = np.random.default_rng(4)
    n = 30
    close = pd.Series(100 + rng.normal(0, 1, n).cumsum())
    high = close + rng.uniform(0.5, 2, n)
    low = close - rng.uniform(0.5, 2, n)
    a = atr(high, low, close, 14)
    assert (a.dropna() >= 0).all()


def test_returns_first_nan():
    s = pd.Series([100, 110, 105], dtype=float)
    r = returns(s)
    assert np.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(0.10)
    assert r.iloc[2] == pytest.approx(-5 / 110)


def test_log_returns_first_nan():
    s = pd.Series([100, 110, 105], dtype=float)
    r = log_returns(s)
    assert np.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(np.log(110 / 100))


def test_volatility_positive():
    rng = np.random.default_rng(5)
    s = pd.Series(100 + rng.normal(0, 1, 100).cumsum(), dtype=float)
    v = volatility(s, 20)
    assert (v.dropna() >= 0).all()


def test_indicators_on_sample_bars(sample_bars_df):
    """跑通整个流程，确保不报错。"""
    close = sample_bars_df["close"]
    ma(close, 20)
    macd(close)
    rsi(close, 14)
    bollinger(close, 20)
