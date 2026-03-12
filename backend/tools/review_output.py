"""校核报告输出工具：写入 JSON 和 Markdown 格式。"""

from __future__ import annotations

import json
from pathlib import Path

from backend.models.review import IssueSeverity, ReviewReport


def write_review_report_json(report: ReviewReport, output_path: Path) -> None:
    """将 ReviewReport 序列化为 JSON 文件。"""
    data = report.model_dump(mode="json")
    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def write_review_report_md(report: ReviewReport, output_path: Path) -> None:
    """将 ReviewReport 渲染为 Markdown 报告。"""
    lines: list[str] = [
        "# 竞标文件校核报告",
        "",
        f"**报告ID：** {report.report_id}",
        f"**校核文件：** {report.bid_file}",
        f"**生成时间：** {report.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
        f"**通过率：** {report.pass_rate:.1f}%",
        f"**废标风险数：** {report.fatal_count}",
        "",
        "## 问题概览",
        "",
        "| 严重度 | 数量 |",
        "|--------|------|",
    ]
    for sev in [IssueSeverity.FATAL, IssueSeverity.HIGH, IssueSeverity.MEDIUM, IssueSeverity.LOW]:
        count = report.summary.get(sev, 0)
        lines.append(f"| {sev.value} | {count} |")

    lines.extend(["", "## 问题详情", ""])

    if not report.issues:
        lines.append("*未发现问题。*")
    else:
        for idx, issue in enumerate(report.issues, 1):
            lines.extend([
                f"### {idx}. [{issue.severity.value.upper()}] {issue.location}",
                "",
                f"- **分类：** {issue.category.value}",
                f"- **描述：** {issue.description}",
                f"- **建议：** {issue.suggestion}",
            ])
            if issue.evidence:
                lines.append(f"- **证据：** {issue.evidence}")
            lines.append(f"- **可自动修复：** {'是' if issue.auto_fixable else '否'}")
            lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
