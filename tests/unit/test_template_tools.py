"""模板解析工具单元测试。"""

import pytest
from pathlib import Path
from docx import Document
from docx.shared import Pt

from backend.tools.template_tools import parse_docx_template, extract_placeholders
from backend.models.template import TemplateSchema, TemplateSection


def _make_sample_docx(path: Path) -> Path:
    """创建一个包含多级标题和占位符的示例 docx。"""
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("{{项目名称}}是本次竞标的核心项目。")
    doc.add_heading("1.1 背景与意义", level=2)
    doc.add_paragraph("请在此处描述项目背景。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("{{投标单位}}的技术方案如下：")
    doc.save(str(path))
    return path


def test_parse_docx_template(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))

    assert isinstance(schema, TemplateSchema)
    assert schema.doc_type == "bid_doc"
    assert len(schema.sections) >= 2
    # 第一章应该有子节
    first = schema.sections[0]
    assert "第一章" in first.title or "项目概述" in first.title
    assert first.level == 1


def test_extract_placeholders(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))
    assert "{{项目名称}}" in schema.placeholders
    assert "{{投标单位}}" in schema.placeholders


def test_section_style_anchor(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))
    for section in schema.sections:
        assert section.style_anchor != ""
