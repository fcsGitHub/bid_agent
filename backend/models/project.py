"""项目信息和大纲相关数据模型。"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field


class ProjectProfile(BaseModel):
    """竞标项目基本信息。"""

    project_id: str
    project_name: str
    bidder_name: str
    tender_org: str
    project_type: str
    budget: Optional[float] = None
    deadline: Optional[date] = None
    special_requirements: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class OutlineItem(BaseModel):
    """竞标文件大纲单元，对应 outline.json 的元素。"""

    item_id: str
    title: str
    level: int
    writing_instruction: str = ""
    key_points: list[str] = Field(default_factory=list)
    word_limit: Optional[int] = None
    children: list["OutlineItem"] = Field(default_factory=list)
