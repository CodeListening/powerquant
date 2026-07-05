"""report 单元测试。"""

from __future__ import annotations

from pathlib import Path

from powerquant.report import Report, ReportSection, save_report, symbol_output_dir


def test_section_add_kv_formats():
    s = ReportSection("Title")
    s.add_kv("ROI", 0.12345, fmt="{:.2%}")
    assert "- **ROI**：12.35%" in s.lines[0]


def test_section_add_table():
    s = ReportSection("Title")
    s.add_table(["A", "B"], [[1, 2], [3, 4]])
    assert "| A | B |" in s.lines[0]
    assert "| 1 | 2 |" in s.lines[2]


def test_report_render_basic():
    r = Report(title="测试", subtitle="副标题")
    r.meta["日期"] = "2024-01-01"
    s = r.section("章节")
    s.add("内容")
    md = r.render()
    assert "# 测试" in md
    assert "_副标题_" in md
    assert "日期：2024-01-01" in md
    assert "## 章节" in md
    assert "内容" in md


def test_save_report_writes_file(tmp_path: Path):
    r = Report(title="测试")
    r.section("S1").add("hello")
    out = save_report(r, tmp_path)
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "hello" in content


def test_save_report_with_extra_files(tmp_path: Path):
    r = Report(title="测试")
    save_report(r, tmp_path, extra_files={"data.json": '{"a":1}'})
    assert (tmp_path / "data.json").read_text() == '{"a":1}'


def test_symbol_output_dir():
    d = symbol_output_dir("600519.XSHG", base="output", date_str="2024-01-01")
    assert d == Path("output") / "2024-01-01" / "600519.XSHG"
