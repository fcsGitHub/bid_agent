"""文件输出工具：组装 docx、生成 JSON 报告。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt

from backend.models.generation import DraftSection

_FAILED_PLACEHOLDER = "[本章节生成失败，请人工补写]"


def assemble_docx(
    draft_sections: list[DraftSection],
    output_path: Path,
    template_path: Path | None = None,
) -> None:
    """将 DraftSection 列表组装成 docx 文档。

    若提供 template_path，基于模板创建以保留样式；否则创建新文档。
    """
    if template_path and Path(template_path).exists():
        doc = Document(str(template_path))
        # 清空模板正文（保留样式）
        for el in list(doc.element.body):
            doc.element.body.remove(el)
    else:
        doc = Document()

    for section in draft_sections:
        # 写标题
        level = _infer_heading_level(section.title)
        doc.add_heading(section.title, level=level)

        # 写正文
        if section.status == "failed":
            p = doc.add_paragraph(_FAILED_PLACEHOLDER)
            p.runs[0].bold = True
        elif section.content:
            for line in section.content.split("\n"):
                if line.strip():
                    doc.add_paragraph(line)

    doc.save(str(output_path))


def _infer_heading_level(title: str) -> int:
    """从标题文字推断层级（简单规则）。"""
    import re
    if re.match(r"^第[一二三四五六七八九十百\d]+章", title):
        return 1
    if re.match(r"^\d+\.\d+\s", title):
        return 2
    if re.match(r"^\d+\.\d+\.\d+\s", title):
        return 3
    return 1


def write_generation_report(
    draft_sections: list[DraftSection], output_path: Path
) -> None:
    """输出 generation_report.json。"""
    failed = [s.section_id for s in draft_sections if s.status == "failed"]
    unresolved_count = sum(len(s.unresolved_items) for s in draft_sections)
    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "total_sections": len(draft_sections),
        "completed_sections": len([s for s in draft_sections if s.status != "failed"]),
        "failed_sections": failed,
        "total_unresolved_items": unresolved_count,
        "total_tokens_used": sum(s.token_usage for s in draft_sections),
        "sections": [
            {
                "section_id": s.section_id,
                "title": s.title,
                "status": s.status,
                "token_usage": s.token_usage,
                "unresolved_count": len(s.unresolved_items),
                "error_message": s.error_message,
            }
            for s in draft_sections
        ],
    }
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def write_unresolved_items(
    draft_sections: list[DraftSection], output_path: Path
) -> None:
    """输出 unresolved_items.json，列出所有需要人工确认的项。"""
    items = []
    for section in draft_sections:
        for item in section.unresolved_items:
            items.append({
                "section_id": section.section_id,
                "section_title": section.title,
                "item": item,
            })
    data = {
        "generated_at": datetime.utcnow().isoformat(),
        "total_count": len(items),
        "items": items,
    }
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
