"""校核报告相关数据模型。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class IssueSeverity(str, Enum):
    FATAL = "fatal"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IssueCategory(str, Enum):
    COMPLETENESS = "completeness"
    CONSISTENCY = "consistency"
    COMPLIANCE = "compliance"
    EVIDENCE = "evidence"
    FORMAT = "format"
    FATAL_RISK = "fatal_risk"


class ReviewIssue(BaseModel):
    """单个校核问题。"""

    issue_id: str
    severity: IssueSeverity
    category: IssueCategory
    location: str
    description: str
    evidence: Optional[str] = None
    suggestion: str
    # True 表示可通过 POST /tasks/rewrite/{project_id} 自动修复（Phase 2）
    # MVP 阶段前端仅展示此标记
    auto_fixable: bool = False


class ReviewReport(BaseModel):
    """完整校核报告。"""

    report_id: str
    bid_file: str
    created_at: datetime
    issues: list[ReviewIssue]
    summary: dict[IssueSeverity, int]
    fatal_count: int
    pass_rate: float
