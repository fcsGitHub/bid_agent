"""模板解析结果数据模型。"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class TemplateSection(BaseModel):
    """模板中的单个章节节点。"""

    section_id: str
    title: str
    level: int
    content_hint: str = ""
    is_fixed: bool = False
    has_table: bool = False
    table_headers: list[str] = Field(default_factory=list)
    # Word 段落样式名称，如 "Heading 1"、"正文"、"表格内容"
    style_anchor: str = "Normal"
    parent_id: Optional[str] = None
    children: list["TemplateSection"] = Field(default_factory=list)


class TemplateSchema(BaseModel):
    """解析后的完整模板结构。"""

    template_id: str
    file_path: str
    doc_type: Literal["bid_doc", "ppt"]
    sections: list[TemplateSection] = Field(default_factory=list)
    # 文档全局样式：font_family, font_size, line_spacing, heading_styles
    global_styles: dict[str, Any] = Field(default_factory=dict)
    # 模板中的占位符列表，如 ["{{项目名称}}", "{{投标单位}}"]
    placeholders: list[str] = Field(default_factory=list)
