"""Markdown 报告生成器。

统一格式：每个技能输出一份 Markdown 报告，落 output/{date}/{symbol}/report.md
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date as date_cls
from pathlib import Path
from typing import Any


@dataclass
class ReportSection:
    """报告章节：标题 + 多行内容。"""

    title: str
    lines: list[str] = field(default_factory=list)

    def add(self, line: str) -> None:
        self.lines.append(line)

    def add_kv(self, key: str, value: Any, *, fmt: str | None = None) -> None:
        if fmt and isinstance(value, (int, float)):
            text = fmt.format(value)
        else:
            text = str(value)
        self.lines.append(f"- **{key}**：{text}")

    def add_table(self, headers: list[str], rows: list[list[Any]]) -> None:
        self.lines.append("| " + " | ".join(headers) + " |")
        self.lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
        for row in rows:
            self.lines.append("| " + " | ".join(str(c) for c in row) + " |")

    def render(self) -> str:
        out = [f"## {self.title}", ""]
        out.extend(self.lines)
        return "\n".join(out)


@dataclass
class Report:
    """完整报告。"""

    title: str
    subtitle: str = ""
    sections: list[ReportSection] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def section(self, title: str) -> ReportSection:
        s = ReportSection(title=title)
        self.sections.append(s)
        return s

    def render(self) -> str:
        lines: list[str] = []
        lines.append(f"# {self.title}")
        if self.subtitle:
            lines.append("")
            lines.append(f"_{self.subtitle}_")
        lines.append("")
        if self.meta:
            for k, v in self.meta.items():
                lines.append(f"- {k}：{v}")
            lines.append("")
        for s in self.sections:
            lines.append(s.render())
            lines.append("")
            lines.append("---")
            lines.append("")
        lines.append(f"_PowerQuant 生成 · {date_cls.today().isoformat()}_")
        return "\n".join(lines)


def save_report(
    report: Report,
    output_dir: str | Path,
    *,
    filename: str = "report.md",
    extra_files: dict[str, str] | None = None,
) -> Path:
    """保存报告 + 附属文件（图表路径等）。

    返回 report.md 的绝对路径。
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    md_path = out_dir / filename
    md_path.write_text(report.render(), encoding="utf-8")

    if extra_files:
        for name, content in extra_files.items():
            (out_dir / name).write_text(content, encoding="utf-8")

    return md_path


def today_output_root(base: str | Path = "output") -> Path:
    """返回 output/{today}/ 目录。"""
    return Path(base) / date_cls.today().isoformat()


def symbol_output_dir(
    symbol: str,
    *,
    base: str | Path = "output",
    date_str: str | None = None,
) -> Path:
    """返回 output/{date}/{symbol}/ 目录。"""
    d = date_str or date_cls.today().isoformat()
    return Path(base) / d / symbol


def to_json_summary(data: dict[str, Any]) -> str:
    """格式化 JSON 摘要（用于程序化读取）。"""
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)
