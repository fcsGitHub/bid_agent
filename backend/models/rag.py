"""RAG 检索结果数据模型。"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class EvidenceChunk(BaseModel):
    """RAG 检索返回的证据片段。"""

    chunk_id: str
    source_file: str
    page_num: Optional[int] = None
    content: str
    relevance_score: float
    rerank_score: Optional[float] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
