"""测试公共 fixture。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest


FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    FIXTURES_DIR.mkdir(exist_ok=True)
    return FIXTURES_DIR


@pytest.fixture
def sample_bars_df() -> pd.DataFrame:
    """构造 60 日样本 K 线。"""
    import numpy as np

    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-01-01", periods=60, freq="B")
    base = 100.0
    rets = rng.normal(0.001, 0.02, 60)
    close = base * np.cumprod(1 + rets)
    high = close * (1 + rng.uniform(0, 0.02, 60))
    low = close * (1 - rng.uniform(0, 0.02, 60))
    open_ = (high + low) / 2
    volume = rng.integers(1e6, 1e7, 60).astype(float)

    return pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        },
        index=dates,
    )


@pytest.fixture
def sample_instruments() -> list[dict]:
    return [
        {"order_book_id": "600519.XSHG", "symbol": "600519", "exchange": "XSHG", "name": "贵州茅台", "type": "stock"},
        {"order_book_id": "000858.XSHE", "symbol": "000858", "exchange": "XSHE", "name": "五粮液", "type": "stock"},
        {
            "order_book_id": "RB88.SHFE",
            "symbol": "RB88",
            "exchange": "SHFE",
            "name": "螺纹钢主力连续",
            "type": "futures",
        },
    ]


@pytest.fixture
def fake_bars_json() -> list[dict]:
    """从 fixture 文件读取（如果有）；否则用样本。"""
    fp = FIXTURES_DIR / "bars_600519.json"
    if fp.exists():
        return json.loads(fp.read_text(encoding="utf-8"))
    import numpy as np

    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-01-01", periods=60, freq="B")
    base = 100.0
    rets = rng.normal(0.001, 0.02, 60)
    close = base * np.cumprod(1 + rets)
    return [
        {
            "ts": d.isoformat(),
            "open": float(c * 0.99),
            "high": float(c * 1.01),
            "low": float(c * 0.98),
            "close": float(c),
            "volume": float(1e6),
        }
        for d, c in zip(dates, close)
    ]
