"""LangGraph 工作流状态类型定义。"""

from __future__ import annotations

from typing import Optional, TypedDict

from backend.models.generation import DraftSection
from backend.models.project import OutlineItem, ProjectProfile
from backend.models.ppt import SlideSpec
from backend.models.review import ReviewReport
from backend.models.template import TemplateSchema


class BaseWorkflowState(TypedDict):
    """所有工作流共享的基础状态字段（total=True，必填字段用 Optional 标注可空）。"""

    task_id: str
    project_id: str
    project_profile: ProjectProfile
    status: str
    error: Optional[str]
    progress: int
    logs: list[str]
    cancel_requested: bool


class GenerateBidDocState(BaseWorkflowState):
    """Workflow A：generate_bid_doc 状态。只存纯数据，运行时依赖通过闭包注入。"""

    template_schema: Optional[TemplateSchema]
    outline: Optional[list[OutlineItem]]
    draft_sections: list[DraftSection]
    unresolved_items: list[str]
    output_docx_path: Optional[str]
    generation_report: Optional[dict]


class ReviewBidDocState(BaseWorkflowState):
    bid_file_path: str
    bid_text: Optional[str]
    review_rules: Optional[str]
    all_issues: list
    review_report: Optional[ReviewReport]
    output_report_json: Optional[str]
    output_report_md: Optional[str]


class BidToPptState(BaseWorkflowState):
    bid_file_path: str
    ppt_template_path: str
    page_limit: int
    bid_text: Optional[str]
    available_layouts: list[str]
    slide_specs: list[SlideSpec]
    output_pptx_path: Optional[str]
    ppt_outline: Optional[dict]
