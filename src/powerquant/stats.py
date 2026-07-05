"""统计套利工具：协整、ADF、半衰期、Z-score。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from arch.unitroot import ADF
from statsmodels.regression.linear_model import OLS
from statsmodels.tools.tools import add_constant

from powerquant.exceptions import ComputeError


@dataclass(frozen=True)
class CointegrationResult:
    """协整检验结果。"""

    hedge_ratio: float  # β：y = α + β * x + ε
    intercept: float
    adf_stat: float
    p_value: float
    half_life: float | None  # 半衰期（天），None 表示无法估计
    is_cointegrated: bool  # p_value < 0.05 即认为协整
    n_obs: int

    def __str__(self) -> str:
        return (
            f"CointegrationResult(hedge_ratio={self.hedge_ratio:.4f}, "
            f"p_value={self.p_value:.4f}, half_life={self.half_life}, "
            f"is_cointegrated={self.is_cointegrated}, n_obs={self.n_obs})"
        )


def cointegration_test(
    y: pd.Series,
    x: pd.Series,
    *,
    significance: float = 0.05,
) -> CointegrationResult:
    """Engle-Granger 两步法协整检验。

    步骤：
        1. OLS 回归 y = α + β * x，得到残差 ε
        2. 对 ε 做 ADF 检验
        3. 估计 OU 半衰期

    参数：
        y, x：对齐的价格序列（已 dropna）
        significance：显著性阈值，默认 0.05
    """
    aligned = pd.concat([y, x], axis=1).dropna()
    if len(aligned) < 30:
        raise ComputeError(f"协整检验需要至少 30 个有效观测，实际只有 {len(aligned)}。请扩大时间范围。")

    y_clean = aligned.iloc[:, 0]
    x_clean = aligned.iloc[:, 1]

    # Step 1: OLS
    X = add_constant(x_clean)
    model = OLS(y_clean.values.astype(float), X.values.astype(float)).fit()
    alpha = float(model.params[0])
    beta = float(model.params[1])
    resid = pd.Series(
        model.resid,
        index=y_clean.index,
    )

    # Step 2: ADF（残差均值已由回归吸收，用无截距 "n"）
    try:
        try:
            adf = ADF(resid.values, trend="n")
        except ValueError:
            # 旧版 arch 用 "nc"
            adf = ADF(resid.values, trend="nc")
        adf_stat = float(adf.stat)
        p_value = float(adf.pvalue)
    except Exception as e:
        raise ComputeError(f"ADF 检验失败：{e}") from e

    # Step 3: half-life
    half_life = _half_life_ou(resid)

    return CointegrationResult(
        hedge_ratio=beta,
        intercept=alpha,
        adf_stat=adf_stat,
        p_value=p_value,
        half_life=half_life,
        is_cointegrated=p_value < significance,
        n_obs=len(aligned),
    )


def _half_life_ou(resid: pd.Series) -> float | None:
    """OU 过程半衰期：Δε_t = -λ * ε_{t-1} + noise，half_life = ln(2) / λ。"""
    try:
        eps = resid.astype(float)
        delta = eps.diff().dropna()
        lag = eps.shift(1).dropna()
        common = delta.index.intersection(lag.index)
        delta = delta.loc[common]
        lag = lag.loc[common]
        if len(common) < 10:
            return None
        X = add_constant(lag.values)
        m = OLS(delta.values, X).fit()
        lam = -m.params[1]
        if lam <= 0:
            return None  # 不收敛
        return float(np.log(2) / lam)
    except Exception:
        return None


def zscore(series: pd.Series, window: int | None = None) -> pd.Series:
    """Z-score。window=None 表示全样本标准化。"""
    if window is None:
        mu = series.mean()
        sigma = series.std(ddof=0)
        return (series - mu) / sigma if sigma > 0 else pd.Series(0.0, index=series.index)
    if window < 2:
        raise ValueError(f"window 必须 >= 2，收到 {window}")
    mu = series.rolling(window=window).mean()
    sigma = series.rolling(window=window).std(ddof=0)
    return (series - mu) / sigma.replace(0, np.nan)


def spread(
    y: pd.Series,
    x: pd.Series,
    hedge_ratio: float,
    intercept: float = 0.0,
) -> pd.Series:
    """价差序列：s = y - (intercept + hedge_ratio * x)。"""
    return y - (intercept + hedge_ratio * x)


def bollinger_threshold(
    series: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> tuple[float, float, float]:
    """返回 (upper, mid, lower) 用于开仓/平仓阈值。"""
    mid = float(series.mean())
    sigma = float(series.std(ddof=0))
    return mid + num_std * sigma, mid, mid - num_std * sigma


def correlation(
    a: pd.Series,
    b: pd.Series,
    window: int | None = None,
) -> pd.Series | float:
    """相关性。window=None 表示全样本。"""
    aligned = pd.concat([a, b], axis=1).dropna()
    if window is None:
        return float(aligned.iloc[:, 0].corr(aligned.iloc[:, 1]))
    return aligned.iloc[:, 0].rolling(window=window).corr(aligned.iloc[:, 1])


def rolling_beta(
    y: pd.Series,
    x: pd.Series,
    window: int = 60,
) -> pd.Series:
    """滚动 beta：y 对 x 的回归系数。"""
    aligned = pd.concat([y, x], axis=1).dropna()
    cov = aligned.iloc[:, 0].rolling(window=window).cov(aligned.iloc[:, 1])
    var = aligned.iloc[:, 1].rolling(window=window).var()
    return cov / var.replace(0, np.nan)


def percentile_score(value: float, history: pd.Series) -> float:
    """历史分位（百分比）。"""
    clean = history.dropna()
    if len(clean) == 0:
        return float("nan")
    return float((clean <= value).sum() / len(clean) * 100.0)
