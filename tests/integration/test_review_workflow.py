"""Workflow B 集成测试（mock LLM，无需真实 API）。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from docx import Document

from backend.models.project import ProjectProfile
from backend.workflows.review_bid_doc import run_review_workflow


@pytest.fixture
def project_profile():
    return ProjectProfile(
        project_id="test_proj", project_name="智慧园区",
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


@pytest.mark.asyncio
async def test_review_workflow_runs_end_to_end(
    tmp_path, project_profile, sample_bid_doc
):
    workspace = tmp_path / "workspace" / "test_proj"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value="[]")

    import numpy as np
    mock_embedder = MagicMock()
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    result = await run_review_workflow(
        task_id="test_review_001",
        project_profile=project_profile,
        bid_file_path=sample_bid_doc,
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
        review_rules_text="检查文件完整性和合规性。",
    )

    assert result["status"] == "completed"
    assert (workspace / "outputs" / "review_report.json").exists()
    assert (workspace / "outputs" / "review_report.md").exists()


@pytest.mark.asyncio
async def test_review_workflow_parses_llm_issues(
    tmp_path, project_profile, sample_bid_doc
):
    workspace = tmp_path / "workspace" / "test_proj2"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    issue_json = json.dumps([{
        "severity": "high",
        "location": "第二章 技术方案 > 第1段",
        "description": "技术方案缺少安全设计说明",
        "suggestion": "补充信息安全章节",
        "evidence": None,
        "auto_fixable": True,
    }])

    call_count = 0

    async def mock_chat(messages, **kwargs):
        nonlocal call_count
        call_count += 1
        return issue_json if call_count == 1 else "[]"

    mock_llm = MagicMock()
    mock_llm.chat = mock_chat

    import numpy as np
    mock_embedder = MagicMock()
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    result = await run_review_workflow(
        task_id="test_review_002",
        project_profile=project_profile,
        bid_file_path=sample_bid_doc,
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
    )

    assert result["status"] == "completed"
    report = result["review_report"]
    assert len(report.issues) == 1
    assert report.issues[0].severity.value == "high"


@pytest.mark.asyncio
async def test_review_workflow_respects_cancel_requested(
    tmp_path, project_profile, sample_bid_doc
):
    """Setting cancel_requested=True in initial state should short-circuit to cancelled."""
    workspace = tmp_path / "workspace" / "test_proj_cancel"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value="[]")

    import numpy as np
    mock_embedder = MagicMock()
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    # Directly invoke with cancel_requested=True via initial state override
    from backend.workflows.review_bid_doc import build_review_workflow_graph
    from backend.models.workflow import ReviewBidDocState

    app = build_review_workflow_graph(
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
    )
    initial_state: ReviewBidDocState = {
        "task_id": "cancel_test",
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": True,
        "bid_file_path": str(sample_bid_doc),
        "bid_text": None,
        "review_rules": "",
        "all_issues": [],
        "review_report": None,
        "output_report_json": None,
        "output_report_md": None,
    }
    result = await app.ainvoke(initial_state)
    assert result["status"] == "cancelled"
    # No output files should have been written
    assert not (workspace / "outputs" / "review_report.json").exists()
