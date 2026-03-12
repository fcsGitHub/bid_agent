"""数据模型单元测试。"""

from datetime import date, datetime
from backend.models.project import ProjectProfile, OutlineItem
from backend.models.template import TemplateSection, TemplateSchema
from backend.models.rag import EvidenceChunk
from backend.models.generation import DraftSection
from backend.models.review import ReviewIssue, ReviewReport, IssueSeverity, IssueCategory
from backend.models.ppt import SlideSpec
from backend.models.workflow import GenerateBidDocState, ReviewBidDocState, BidToPptState


def test_project_profile_creation():
    p = ProjectProfile(
        project_id="proj_001",
        project_name="某市智慧园区项目",
        bidder_name="科技有限公司",
        tender_org="某市住建局",
        project_type="服务类",
    )
    assert p.project_id == "proj_001"
    assert p.special_requirements == []


def test_outline_item_nested():
    child = OutlineItem(
        item_id="1.1", title="系统架构", level=2,
        writing_instruction="描述整体架构", key_points=["微服务", "云原生"]
    )
    parent = OutlineItem(
        item_id="1", title="技术方案", level=1,
        writing_instruction="技术方案总章", key_points=[], children=[child]
    )
    assert len(parent.children) == 1
    assert parent.children[0].item_id == "1.1"


def test_template_section_hierarchy():
    child = TemplateSection(
        section_id="s1.1", title="1.1 背景", level=2,
        content_hint="", is_fixed=False, has_table=False,
        table_headers=[], style_anchor="Heading 2"
    )
    section = TemplateSection(
        section_id="s1", title="1 概述", level=1,
        content_hint="", is_fixed=False, has_table=False,
        table_headers=[], style_anchor="Heading 1",
        children=[child]
    )
    assert section.children[0].section_id == "s1.1"


def test_evidence_chunk():
    chunk = EvidenceChunk(
        chunk_id="c1", source_file="company_profile.docx",
        content="公司成立于2010年，具有...", relevance_score=0.85
    )
    assert chunk.rerank_score is None


def test_draft_section_defaults():
    draft = DraftSection(
        section_id="s1", title="技术方案",
        content="本项目采用微服务架构...", token_usage=500
    )
    assert draft.status == "draft"
    assert draft.unresolved_items == []
    assert draft.evidence_refs == []


def test_review_issue():
    issue = ReviewIssue(
        issue_id="i001",
        severity=IssueSeverity.FATAL,
        category=IssueCategory.COMPLETENESS,
        location="第3章 > 第1节",
        description="缺少资质证书列表",
        suggestion="补充 ISO 认证、安全生产许可证等",
        auto_fixable=False,
    )
    assert issue.severity == "fatal"


def test_review_report_summary():
    issues = [
        ReviewIssue(
            issue_id="i001", severity=IssueSeverity.FATAL,
            category=IssueCategory.FATAL_RISK, location="第1章",
            description="废标项", suggestion="修正", auto_fixable=False,
        )
    ]
    report = ReviewReport(
        report_id="r001", bid_file="bid.docx",
        created_at=datetime.now(), issues=issues,
        summary={IssueSeverity.FATAL: 1}, fatal_count=1, pass_rate=0.0
    )
    assert report.fatal_count == 1


def test_slide_spec():
    slide = SlideSpec(
        slide_index=0, layout_name="标题幻灯片",
        title="项目汇报", body_points=["要点1", "要点2"],
        has_table=False, speaker_notes="", source_section_id="outline_0"
    )
    assert slide.slide_index == 0


def test_generate_bid_doc_state_defaults():
    state = GenerateBidDocState(
        task_id="t1", project_id="p1",
        project_profile=ProjectProfile(
            project_id="p1", project_name="test",
            bidder_name="bider", tender_org="org", project_type="服务类"
        ),
        status="pending", progress=0, logs=[], cancel_requested=False,
        draft_sections=[], unresolved_items=[],
        error=None, template_schema=None, outline=None,
        output_docx_path=None, generation_report=None,
    )
    assert state["template_schema"] is None
    assert state["cancel_requested"] is False


def test_review_bid_doc_state_has_bid_text_field():
    from backend.models.workflow import ReviewBidDocState
    import typing
    hints = typing.get_type_hints(ReviewBidDocState)
    assert "bid_text" in hints


def test_bid_to_ppt_state_has_bid_text_and_layouts():
    from backend.models.workflow import BidToPptState
    import typing
    hints = typing.get_type_hints(BidToPptState)
    assert "bid_text" in hints, "bid_text field missing"
    assert "available_layouts" in hints, "available_layouts field missing"
