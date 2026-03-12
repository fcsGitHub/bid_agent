"""章节生成结果数据模型。"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from backend.models.rag import EvidenceChunk


class DraftSection(BaseModel):
    """单个章节的生成草稿。"""

    section_id: str
    title: str
    content: str = ""
    evidence_refs: list[EvidenceChunk] = Field(default_factory=list)
    unresolved_items: list[str] = Field(default_factory=list)
    token_usage: int = 0
    status: Literal["draft", "confirmed", "rewrite_needed", "failed"] = "draft"
    error_message: Optional[str] = None
