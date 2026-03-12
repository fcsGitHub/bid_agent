"""PPT 生成相关数据模型。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class SlideSpec(BaseModel):
    """单张幻灯片规格。"""

    slide_index: int
    layout_name: str
    title: str
    body_points: list[str] = Field(default_factory=list)
    has_table: bool = False
    table_data: Optional[list[list[str]]] = None
    speaker_notes: str = ""
    # Workflow C extract_outline 步骤本地分配的章节 ID，与 Workflow A 无关
    source_section_id: str = ""
