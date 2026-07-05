"""screen_stocks 排名相关回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


_SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "screen_stocks.py"
_spec = importlib.util.spec_from_file_location("screen_stocks", _SCRIPT_PATH)
screen_stocks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(screen_stocks)


def test_rank_by_descending_default():
    """默认降序：最大值在前。"""
    rows = [
        {"name": "A", "ret_20d": 0.05},
        {"name": "B", "ret_20d": 0.15},
        {"name": "C", "ret_20d": -0.10},
    ]
    out = screen_stocks.rank_by(rows, "ret_20d", top=2)
    assert [r["name"] for r in out] == ["B", "A"]


def test_rank_by_ascending_for_oversold():
    """升序场景：跌幅最深的（最负值）应排第一。"""
    rows = [
        {"name": "京粮", "ret_20d": -0.1070},
        {"name": "顺发", "ret_20d": -0.1068},
        {"name": "招金", "ret_20d": -0.1107},  # 最跌
        {"name": "茅台", "ret_20d": -0.0616},  # 跌得最少
    ]
    out = screen_stocks.rank_by(rows, "ret_20d", descending=False, top=3)
    # 升序：最负的在前
    assert out[0]["name"] == "招金"
    assert out[1]["name"] == "京粮"
    assert out[2]["name"] == "顺发"
    # 茅台跌得最少，不应出现在 top3
    assert "茅台" not in [r["name"] for r in out]


def test_rank_by_skips_nan():
    """NaN 值应被跳过。"""
    rows = [
        {"name": "A", "ret_20d": float("nan")},
        {"name": "B", "ret_20d": 0.10},
    ]
    out = screen_stocks.rank_by(rows, "ret_20d")
    assert len(out) == 1
    assert out[0]["name"] == "B"


def test_rank_by_top_truncation():
    rows = [{"name": str(i), "ret_20d": i} for i in range(10)]
    out = screen_stocks.rank_by(rows, "ret_20d", top=3)
    assert len(out) == 3


def test_format_rank_value_ret_is_percentage():
    assert screen_stocks._format_rank_value(0.05, "ret_20d") == "+5.00%"
    assert screen_stocks._format_rank_value(-0.10, "ret_5d") == "-10.00%"


def test_format_rank_value_volume_is_thousands():
    assert screen_stocks._format_rank_value(5_000_000, "avg_volume_20d") == "5,000,000"
