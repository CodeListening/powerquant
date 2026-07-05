"""stats 单元测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from powerquant.exceptions import ComputeError
from powerquant.stats import (
    cointegration_test,
    zscore,
    spread,
    bollinger_threshold,
    correlation,
    rolling_beta,
    percentile_score,
)


def test_zscore_window_none():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    z = zscore(s)
    assert z.iloc[0] == pytest.approx(-1.4142135, rel=1e-3)
    assert z.iloc[-1] == pytest.approx(1.4142135, rel=1e-3)


def test_zscore_window_rolling():
    s = pd.Series(np.random.default_rng(1).normal(0, 1, 100))
    z = zscore(s, window=20)
    assert len(z) == len(s)
    assert z.iloc[:19].isna().all()


def test_zscore_window_too_small():
    with pytest.raises(ValueError):
        zscore(pd.Series([1, 2, 3]), window=1)


def test_spread_formula():
    y = pd.Series([10, 11, 12], dtype=float)
    x = pd.Series([2, 2, 2], dtype=float)
    s = spread(y, x, hedge_ratio=2.0, intercept=1.0)
    # s = y - (1 + 2*x) = 10-5, 11-5, 12-5 = 5, 6, 7
    assert s.iloc[0] == pytest.approx(5.0)
    assert s.iloc[2] == pytest.approx(7.0)


def test_bollinger_threshold():
    s = pd.Series(np.random.default_rng(2).normal(0, 1, 100))
    upper, mid, lower = bollinger_threshold(s, num_std=2.0)
    assert upper > mid > lower


def test_correlation_full_series():
    rng = np.random.default_rng(3)
    a = pd.Series(rng.normal(0, 1, 100))
    b = a * 1.5 + rng.normal(0, 0.5, 100)  # 强相关
    corr = correlation(a, b)
    assert 0.5 < corr < 1.0


def test_correlation_window():
    rng = np.random.default_rng(4)
    a = pd.Series(rng.normal(0, 1, 100))
    b = a + rng.normal(0, 1, 100)
    c = correlation(a, b, window=20)
    assert len(c) == 100


def test_rolling_beta():
    rng = np.random.default_rng(5)
    x = pd.Series(rng.normal(0, 1, 100))
    y = 2 * x + rng.normal(0, 0.5, 100)  # β ≈ 2
    beta = rolling_beta(y, x, window=30)
    valid = beta.dropna()
    # 平均 β 接近 2
    assert 1.5 < valid.mean() < 2.5


def test_percentile_score():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    assert percentile_score(1, s) == pytest.approx(20.0)
    assert percentile_score(3, s) == pytest.approx(60.0)
    assert percentile_score(5, s) == pytest.approx(100.0)


def test_cointegration_with_synthetic_pair():
    """构造一对协整的序列，应该检验出协整。"""
    rng = np.random.default_rng(42)
    n = 500
    x = np.cumsum(rng.normal(0, 1, n)) + 100
    # y = 2*x + 噪声 + 残差（均值回归）
    eps = np.zeros(n)
    for i in range(1, n):
        eps[i] = 0.5 * eps[i - 1] + rng.normal(0, 1)
    y = 2 * x + eps + 50

    result = cointegration_test(pd.Series(y), pd.Series(x))
    assert result.is_cointegrated
    assert 1.5 < result.hedge_ratio < 2.5
    assert result.half_life is not None
    assert result.half_life > 0


def test_cointegration_insufficient_data():
    y = pd.Series([1, 2, 3], dtype=float)
    x = pd.Series([2, 3, 4], dtype=float)
    with pytest.raises(ComputeError):
        cointegration_test(y, x)


def test_cointegration_random_walk_not_cointegrated():
    """两个独立随机游走一般不协整。"""
    rng = np.random.default_rng(7)
    n = 500
    x = pd.Series(np.cumsum(rng.normal(0, 1, n)))
    y = pd.Series(np.cumsum(rng.normal(0, 1, n)))
    result = cointegration_test(y, x)
    # 极可能不协整（p-value 较大）
    assert result.p_value > 0.01  # 留余地，但通常 > 0.1
