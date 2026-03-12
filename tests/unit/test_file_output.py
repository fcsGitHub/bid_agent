"""文件输出工具测试。"""

import json
from pathlib import Path

from docx import Document

from backend.models.generation import DraftSection
from backend.models.rag import EvidenceChunk
from backend.tools.file_output import (
    assemble_docx,
    write_generation_report,
    write_unresolved_items,
)


def _make_drafts() -> list[DraftSection]:
    return [
        DraftSection(
            section_id="s1", title="第一章 项目概述",
            content="本项目旨在建设智慧园区平台。", token_usage=100, status="draft",
        ),
        DraftSection(
            section_id="s2", title="第二章 技术方案",
            content="采用微服务架构，[待确认]具体技术选型。",
            unresolved_items=["具体技术选型"],
            token_usage=200, status="draft",
        ),
        DraftSection(
            section_id="s3", title="第三章 失败章节",
            content="", status="failed", error_message="LLM 调用超时",
        ),
    ]


def test_assemble_docx_creates_file(tmp_path):
    drafts = _make_drafts()
    output_path = tmp_path / "output.docx"
    assemble_docx(drafts, output_path=output_path)
    assert output_path.exists()
    doc = Document(str(output_path))
    full_text = " ".join(p.text for p in doc.paragraphs)
    assert "项目概述" in full_text
    assert "技术方案" in full_text


def test_assemble_docx_failed_section_placeholder(tmp_path):
    drafts = _make_drafts()
    output_path = tmp_path / "output.docx"
    assemble_docx(drafts, output_path=output_path)
    doc = Document(str(output_path))
    full_text = " ".join(p.text for p in doc.paragraphs)
    assert "本章节生成失败" in full_text


def test_write_generation_report(tmp_path):
    drafts = _make_drafts()
    report_path = tmp_path / "generation_report.json"
    write_generation_report(drafts, report_path)
    assert report_path.exists()
    data = json.loads(report_path.read_text(encoding="utf-8"))
    assert data["total_sections"] == 3
    assert data["failed_sections"] == ["s3"]


def test_write_unresolved_items(tmp_path):
    drafts = _make_drafts()
    path = tmp_path / "unresolved_items.json"
    write_unresolved_items(drafts, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["items"]) > 0
    assert any(item["section_id"] == "s2" for item in data["items"])
