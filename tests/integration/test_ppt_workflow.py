"""Workflow C 集成测试（mock LLM，无需真实 API）。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from docx import Document
from pptx import Presentation

from backend.models.project import ProjectProfile
from backend.workflows.bid_to_ppt import run_ppt_workflow


@pytest.fixture
def project_profile():
    return ProjectProfile(
        project_id="test_ppt", project_name="智慧园区",
        bidder_name="科技公司", tender_org="某市政府", project_type="服务类",
    )


@pytest.fixture
def sample_bid_doc(tmp_path):
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("本项目旨在构建智慧园区管理系统。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("采用微服务架构，使用 Kubernetes 部署。")
    path = tmp_path / "bid_document.docx"
    doc.save(str(path))
    return path


@pytest.fixture
def sample_pptx_template(tmp_path):
    """Default python-pptx Presentation has standard slide layouts."""
    prs = Presentation()
    path = tmp_path / "ppt_template.pptx"
    prs.save(str(path))
    return path


# Valid SlideSpec JSON the mock LLM returns
_SAMPLE_SPECS = json.dumps([
    {
        "slide_index": 0,
        "layout_name": "Title Slide",
        "title": "智慧园区建设项目投标汇报",
        "body_points": ["投标单位：科技公司"],
        "has_table": False,
        "table_data": None,
        "speaker_notes": "开场白",
        "source_section_id": "slide_0",
    },
    {
        "slide_index": 1,
        "layout_name": "Title and Content",
        "title": "技术方案",
        "body_points": ["微服务架构", "Kubernetes 部署"],
        "has_table": False,
        "table_data": None,
        "speaker_notes": "",
        "source_section_id": "slide_1",
    },
])


@pytest.mark.asyncio
async def test_ppt_workflow_runs_end_to_end(
    tmp_path, project_profile, sample_bid_doc, sample_pptx_template
):
    workspace = tmp_path / "workspace" / "test_ppt"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=_SAMPLE_SPECS)

    result = await run_ppt_workflow(
        task_id="test_ppt_001",
        project_profile=project_profile,
        bid_file_path=sample_bid_doc,
        ppt_template_path=sample_pptx_template,
        workspace=workspace,
        llm_client=mock_llm,
        page_limit=10,
    )

    assert result["status"] == "completed"
    assert (workspace / "outputs" / "bid_briefing.pptx").exists()
    assert (workspace / "outputs" / "ppt_outline.json").exists()
    assert len(result["slide_specs"]) == 2


@pytest.mark.asyncio
async def test_ppt_workflow_outline_json_structure(
    tmp_path, project_profile, sample_bid_doc, sample_pptx_template
):
    workspace = tmp_path / "workspace" / "test_ppt2"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=_SAMPLE_SPECS)

    result = await run_ppt_workflow(
        task_id="test_ppt_002",
        project_profile=project_profile,
        bid_file_path=sample_bid_doc,
        ppt_template_path=sample_pptx_template,
        workspace=workspace,
        llm_client=mock_llm,
    )

    outline = json.loads(
        (workspace / "outputs" / "ppt_outline.json").read_text(encoding="utf-8")
    )
    assert outline["total_slides"] == 2
    assert outline["slides"][0]["title"] == "智慧园区建设项目投标汇报"
    assert outline["slides"][1]["body_points"] == ["微服务架构", "Kubernetes 部署"]


@pytest.mark.asyncio
async def test_ppt_workflow_respects_cancel_requested(
    tmp_path, project_profile, sample_bid_doc, sample_pptx_template
):
    """cancel_requested=True should short-circuit to cancelled without creating files."""
    workspace = tmp_path / "workspace" / "test_ppt_cancel"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=_SAMPLE_SPECS)

    from backend.workflows.bid_to_ppt import build_ppt_workflow_graph
    from backend.models.workflow import BidToPptState

    app = build_ppt_workflow_graph(workspace=workspace, llm_client=mock_llm)
    initial_state: BidToPptState = {
        "task_id": "cancel_test",
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": True,
        "bid_file_path": str(sample_bid_doc),
        "ppt_template_path": str(sample_pptx_template),
        "page_limit": 20,
        "bid_text": None,
        "available_layouts": [],
        "slide_specs": [],
        "output_pptx_path": None,
        "ppt_outline": None,
    }
    result = await app.ainvoke(initial_state)
    assert result["status"] == "cancelled"
    assert not (workspace / "outputs" / "bid_briefing.pptx").exists()
