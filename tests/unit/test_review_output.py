"""review_output 工具单元测试。"""

import json
import uuid
from datetime import datetime
from pathlib import Path

import pytest

from backend.models.review import (
    IssueSeverity, IssueCategory, ReviewIssue, ReviewReport,
)


def _make_report(issues=None) -> ReviewReport:
    if issues is None:
        issues = [
            ReviewIssue(
                issue_id=str(uuid.uuid4()),
                severity=IssueSeverity.HIGH,
                category=IssueCategory.COMPLETENESS,
                location="第3章 > 第1段",
                description="缺少技术方案详细说明",
                suggestion="补充系统架构图和技术路线",
                auto_fixable=True,
            ),
            ReviewIssue(
                issue_id=str(uuid.uuid4()),
                severity=IssueSeverity.FATAL,
                category=IssueCategory.FATAL_RISK,
                location="资质证明章节",
                description="营业执照副本未附",
                suggestion="立即附上营业执照副本扫描件",
                auto_fixable=False,
            ),
        ]
    summary = {sev: 0 for sev in IssueSeverity}
    for issue in issues:
        summary[issue.severity] += 1
    fatal = summary.get(IssueSeverity.FATAL, 0)
    return ReviewReport(
        report_id=str(uuid.uuid4()),
        bid_file="/workspace/test/inputs/bid.docx",
        created_at=datetime(2026, 3, 12, 10, 0, 0),
        issues=issues,
        summary=summary,
        fatal_count=fatal,
        pass_rate=70.0,
    )


def test_write_review_report_json_creates_file(tmp_path):
    from backend.tools.review_output import write_review_report_json
    report = _make_report()
    out = tmp_path / "review_report.json"
    write_review_report_json(report, out)
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["fatal_count"] == 1
    assert len(data["issues"]) == 2
    assert data["pass_rate"] == 70.0


def test_write_review_report_json_issue_fields(tmp_path):
    from backend.tools.review_output import write_review_report_json
    report = _make_report()
    out = tmp_path / "review_report.json"
    write_review_report_json(report, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    issue = data["issues"][0]
    for field in ("issue_id", "severity", "category", "location", "description", "suggestion"):
        assert field in issue, f"Missing field: {field}"


def test_write_review_report_md_creates_file(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    assert out.exists()


def test_write_review_report_md_contains_issues(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    content = out.read_text(encoding="utf-8")
    assert "缺少技术方案详细说明" in content
    assert "营业执照副本未附" in content
    assert "FATAL" in content or "fatal" in content


def test_write_review_report_md_summary_table(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    content = out.read_text(encoding="utf-8")
    assert "通过率" in content
    assert "|" in content  # markdown table present


def test_write_review_report_empty_issues(tmp_path):
    from backend.tools.review_output import write_review_report_json, write_review_report_md
    report = _make_report(issues=[])
    json_out = tmp_path / "review_report.json"
    md_out = tmp_path / "review_report.md"
    write_review_report_json(report, json_out)
    write_review_report_md(report, md_out)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["issues"] == []
    assert json_out.exists() and md_out.exists()
