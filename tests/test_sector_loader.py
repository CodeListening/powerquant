"""load_sector 回归测试：验证 symbol 列保持字符串、前导 0 不丢。

历史 bug：pd.read_csv 默认把 symbol 列推断为 int64，
000858 → 858，导致深市股票全部调用 pqds 失败（500）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from textwrap import dedent

import pytest

# scripts/ 不是包，用 importlib 直接加载 .py 文件
_SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "analyze_sector.py"
_spec = importlib.util.spec_from_file_location("analyze_sector", _SCRIPT_PATH)
analyze_sector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analyze_sector)


@pytest.fixture
def fake_sectors_csv(tmp_path: Path, monkeypatch) -> Path:
    """构造一个含 0 开头代码的 CSV，并 patch SECTORS_CSV 指向它。"""
    csv = tmp_path / "sectors.csv"
    csv.write_text(
        dedent(
            """\
            sector_name,symbol,exchange,name,weight
            白酒,600519,XSHG,贵州茅台,0.20
            白酒,000858,XSHE,五粮液,0.15
            白酒,000568,XSHE,泸州老窖,0.10
            银行,601398,XSHG,工商银行,0.15
            """
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(analyze_sector, "SECTORS_CSV", csv)
    return csv


def test_symbol_keeps_leading_zeros(fake_sectors_csv):
    """关键回归：000858 不能被读成 858。"""
    members = analyze_sector.load_sector("白酒")
    symbols = [m["symbol"] for m in members]
    assert "000858" in symbols
    assert "858" not in symbols
    assert "000568" in symbols
    assert "568" not in symbols


def test_symbol_column_is_string(fake_sectors_csv):
    """symbol 字段必须是 str 类型，不能是 int。"""
    members = analyze_sector.load_sector("白酒")
    for m in members:
        assert isinstance(m["symbol"], str), f"{m['symbol']} 不是字符串"


def test_all_exchanges_returned(fake_sectors_csv):
    """沪深代码都应正常返回。"""
    members = analyze_sector.load_sector("白酒")
    exchanges = {m["exchange"] for m in members}
    assert exchanges == {"XSHG", "XSHE"}


def test_unknown_sector_raises(fake_sectors_csv):
    with pytest.raises(ValueError, match="未找到"):
        analyze_sector.load_sector("不存在的板块")


def test_real_sectors_csv_safe():
    """对真实 sectors.csv 做冒烟测试：所有深市代码必须保留前导 0。

    防止有人重新生成 CSV 或修改 load_sector 时把 dtype 修没了。
    """
    members = analyze_sector.load_sector("白酒")
    # 白酒板块里所有 XSHE 代码都应以 0 开头
    xshe = [m for m in members if m["exchange"] == "XSHE"]
    assert len(xshe) >= 1, "白酒板块应该至少有一只深市股票"
    for m in xshe:
        sym = m["symbol"]
        assert isinstance(sym, str), f"{sym} 不是字符串（被推断成 int 了）"
        assert sym.startswith("0"), f"{sym} 前导 0 丢了（应为 6 位 0 开头）"
        assert len(sym) == 6, f"{sym} 不是 6 位代码"
