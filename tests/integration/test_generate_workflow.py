# tests/integration/test_generate_workflow.py
"""Workflow A 集成测试（使用 mock LLM，无需真实 API）。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from docx import Document

from backend.models.project import ProjectProfile, OutlineItem
from backend.workflows.generate_bid_doc import run_generate_workflow  # build_generate_workflow 已移除


@pytest.fixture
def project_profile():
    return ProjectProfile(
        project_id="test_proj", project_name="智慧园区系统",
        bidder_name="科技公司", tender_org="某市政府", project_type="服务类",
    )


@pytest.fixture
def outline():
    return [
        OutlineItem(item_id="1", title="第一章 项目概述", level=1,
                    writing_instruction="描述项目背景和目标", key_points=["项目背景", "建设目标"]),
        OutlineItem(item_id="2", title="第二章 技术方案", level=1,
                    writing_instruction="描述技术架构", key_points=["技术路线", "系统架构"]),
    ]


@pytest.fixture
def sample_template(tmp_path):
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("{{项目名称}}相关内容。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("技术说明。")
    path = tmp_path / "template.docx"
    doc.save(str(path))
    return path


@pytest.fixture
def sample_knowledge(tmp_path):
    k_dir = tmp_path / "knowledge"
    k_dir.mkdir()
    (k_dir / "company.txt").write_text("公司具有15年软件开发经验，ISO 9001认证。", encoding="utf-8")
    return k_dir


@pytest.mark.asyncio
async def test_generate_workflow_runs_end_to_end(
    tmp_path, project_profile, outline, sample_template, sample_knowledge
):
    workspace = tmp_path / "workspace" / "test_proj"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value="这是生成的章节内容。")

    import numpy as np
    mock_embedder = MagicMock()
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    result = await run_generate_workflow(
        task_id="test_task_001",
        project_profile=project_profile,
        outline=outline,
        template_path=sample_template,
        knowledge_dir=sample_knowledge,
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
        reranker=None,
    )

    assert result["status"] == "completed"
    assert (workspace / "outputs" / "bid_document.docx").exists()
    assert (workspace / "outputs" / "generation_report.json").exists()
