"""docx 模板解析工具。

从 Word 文档提取章节树、样式锚点、占位符，输出 TemplateSchema。
固定块判断：段落文字不包含 {{}} 且标题 is_fixed=False（默认需要生成）。
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Optional

from docx import Document

from backend.models.template import TemplateSchema, TemplateSection

_PLACEHOLDER_RE = re.compile(r"\{\{[^}]+\}\}")
_HEADING_STYLE_MAP = {
    "heading 1": 1, "heading 2": 2, "heading 3": 3,
    "标题 1": 1, "标题 2": 2, "标题 3": 3,
    "标题1": 1, "标题2": 2, "标题3": 3,
}


def _style_level(style_name: str) -> Optional[int]:
    return _HEADING_STYLE_MAP.get(style_name.lower())


def parse_docx_template(file_path: str) -> TemplateSchema:
    """解析 docx 模板，返回 TemplateSchema。"""
    doc = Document(file_path)
    template_id = str(uuid.uuid4())

    sections: list[TemplateSection] = []
    stack: list[TemplateSection] = []  # 父节点栈
    placeholders: set[str] = set()
    global_styles: dict = {}

    # 提取全局样式
    if doc.styles:
        try:
            normal = doc.styles["Normal"]
            if normal.font and normal.font.name:
                global_styles["font_family"] = normal.font.name
            if normal.font and normal.font.size:
                global_styles["font_size"] = int(normal.font.size.pt)
        except Exception:
            pass

    for para in doc.paragraphs:
        text = para.text.strip()
        style_name = para.style.name if para.style else "Normal"
        level = _style_level(style_name)

        # 提取占位符
        found = _PLACEHOLDER_RE.findall(para.text)
        placeholders.update(found)

        if level is not None and text:
            # 这是一个标题段落
            section = TemplateSection(
                section_id=str(uuid.uuid4()),
                title=text,
                level=level,
                content_hint="",
                is_fixed=False,
                has_table=False,
                table_headers=[],
                style_anchor=style_name,
            )
            # 维护父子关系
            while stack and stack[-1].level >= level:
                stack.pop()
            if stack:
                section.parent_id = stack[-1].section_id
                stack[-1].children.append(section)
            else:
                sections.append(section)
            stack.append(section)
        elif stack and text:
            # 普通段落：更新最近一个 heading 的 content_hint
            if not stack[-1].content_hint:
                stack[-1].content_hint = text[:200]

    # 检测表格
    for table in doc.tables:
        # 找到表格前的最近一个章节
        if stack and table.rows:
            headers = [cell.text.strip() for cell in table.rows[0].cells]
            stack[-1].has_table = True
            if not stack[-1].table_headers:
                stack[-1].table_headers = headers

    return TemplateSchema(
        template_id=template_id,
        file_path=str(file_path),
        doc_type="bid_doc",
        sections=sections,
        global_styles=global_styles,
        placeholders=sorted(placeholders),
    )


def extract_placeholders(file_path: str) -> list[str]:
    """快速提取 docx 中的所有 {{占位符}}。"""
    doc = Document(file_path)
    placeholders: set[str] = set()
    for para in doc.paragraphs:
        placeholders.update(_PLACEHOLDER_RE.findall(para.text))
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                placeholders.update(_PLACEHOLDER_RE.findall(cell.text))
    return sorted(placeholders)
