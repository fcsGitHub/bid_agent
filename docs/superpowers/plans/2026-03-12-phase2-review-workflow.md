# Phase 2: Review Workflow Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Workflow B (`review_bid_doc`) — a 5-node LangGraph pipeline with 6 parallel checkers — plus a single-chapter rewrite endpoint, both wired into the existing FastAPI service.

**Architecture:** Workflow B mirrors Workflow A's closure-injection pattern. A `load_inputs` node extracts bid doc text; a `load_rag` node loads the existing FAISS index; a `run_checkers` node runs 6 `asyncio.gather` coroutines (one per check category); an `aggregate_issues` node deduplicates and builds a `ReviewReport`; a `write_reports` node outputs JSON + Markdown files. The rewrite endpoint is a simple background task (no LangGraph) that reads a section draft, applies issue feedback via LLM, and saves the result.

**Tech Stack:** Python 3.11, FastAPI, LangGraph 0.2.x, python-docx, Jinja2, SQLAlchemy 2.0, pytest, pytest-asyncio

**Known limitations:**
- Background task functions (`_run_review`, `_run_rewrite`) call `SessionLocal()` directly (same pattern as Phase 1's `_run_generate`). They bypass FastAPI's `get_db` DI, so they use the real SQLite file during tests. The API endpoint tests only assert the endpoint response (task creation); they do not wait for background task completion. `get_settings()` returns a module-level singleton — it is not request-scoped and is safe to pass to background tasks.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Modify | `backend/models/workflow.py` | Add `bid_text: Optional[str]` to `ReviewBidDocState` |
| Create | `config/prompts/review/completeness.md` | Jinja2 prompt for completeness checker |
| Create | `config/prompts/review/consistency.md` | Jinja2 prompt for consistency checker |
| Create | `config/prompts/review/compliance.md` | Jinja2 prompt for compliance checker |
| Create | `config/prompts/review/evidence.md` | Jinja2 prompt for evidence checker (uses RAG) |
| Create | `config/prompts/review/format.md` | Jinja2 prompt for format checker |
| Create | `config/prompts/review/fatal_risk.md` | Jinja2 prompt for fatal-risk checker |
| Create | `backend/workflows/review_bid_doc.py` | Workflow B: 5 nodes + 6 checker coroutines |
| Create | `backend/tools/review_output.py` | `write_review_report_json`, `write_review_report_md` |
| Modify | `backend/api/v1/tasks.py` | Add `RewriteRequest` model + `POST /review/{project_id}` + `POST /rewrite/{project_id}` |
| Create | `tests/unit/test_review_output.py` | Unit tests for review_output tools |
| Create | `tests/integration/test_review_workflow.py` | Integration test for Workflow B end-to-end |
| Modify | `tests/integration/test_api.py` | Add tests for review and rewrite trigger endpoints |

---

## Chunk 1: State Model + Prompt Templates + Workflow B

### Task 1: Update ReviewBidDocState

**Files:**
- Modify: `backend/models/workflow.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_models.py — append to existing file
def test_review_bid_doc_state_has_bid_text_field():
    from backend.models.workflow import ReviewBidDocState
    import typing
    hints = typing.get_type_hints(ReviewBidDocState)
    assert "bid_text" in hints
```

- [ ] **Step 2: Run test to verify it fails**

```
pytest tests/unit/test_models.py::test_review_bid_doc_state_has_bid_text_field -v
```
Expected: FAIL — `AssertionError: assert 'bid_text' in {...}`

- [ ] **Step 3: Add `bid_text` field to `ReviewBidDocState`**

Edit `backend/models/workflow.py`, change `ReviewBidDocState` from:
```python
class ReviewBidDocState(BaseWorkflowState):
    bid_file_path: str
    review_rules: Optional[str]
    all_issues: list
    review_report: Optional[ReviewReport]
    output_report_json: Optional[str]
    output_report_md: Optional[str]
```
to:
```python
class ReviewBidDocState(BaseWorkflowState):
    bid_file_path: str
    bid_text: Optional[str]
    review_rules: Optional[str]
    all_issues: list
    review_report: Optional[ReviewReport]
    output_report_json: Optional[str]
    output_report_md: Optional[str]
```

- [ ] **Step 4: Run test to verify it passes**

```
pytest tests/unit/test_models.py::test_review_bid_doc_state_has_bid_text_field -v
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/models/workflow.py tests/unit/test_models.py
git commit -m "feat: add bid_text field to ReviewBidDocState"
```

---

### Task 2: Create Review Prompt Templates

**Files:**
- Create: `config/prompts/review/completeness.md`
- Create: `config/prompts/review/consistency.md`
- Create: `config/prompts/review/compliance.md`
- Create: `config/prompts/review/evidence.md`
- Create: `config/prompts/review/format.md`
- Create: `config/prompts/review/fatal_risk.md`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_prompts.py — append to existing file
def test_review_prompt_templates_exist():
    from pathlib import Path
    # Use absolute path anchored to this file to be cwd-independent
    review_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "review"
    for name in ("completeness", "consistency", "compliance", "evidence", "format", "fatal_risk"):
        assert (review_dir / f"{name}.md").exists(), f"Missing: {name}.md"

def test_review_prompts_render_without_error():
    from pathlib import Path
    from jinja2 import Template
    review_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "review"
    for name in ("completeness", "consistency", "compliance", "evidence", "format", "fatal_risk"):
        tmpl = Template((review_dir / f"{name}.md").read_text(encoding="utf-8"))
        rendered = tmpl.render(
            bid_text="测试竞标文件内容",
            review_rules="必须包含技术方案章节",
            project_name="智慧园区",
            bidder_name="科技公司",
            tender_org="某市政府",
            evidence_chunks=[],
        )
        assert len(rendered) > 50, f"{name}.md renders to empty string"
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/unit/test_prompts.py::test_review_prompt_templates_exist -v
```
Expected: FAIL — `AssertionError: Missing: completeness.md`

- [ ] **Step 3: Create `config/prompts/review/completeness.md`**

```
你是竞标文件校核专家。请检查以下竞标文件的**完整性**，判断是否缺少必要章节或内容。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 校核规则
{{ review_rules if review_rules else "检查文件是否包含：项目概述、技术方案、实施计划、资质证明、报价等必要章节。" }}

## 竞标文件内容
{{ bid_text }}

## 任务
检查文件完整性，找出缺少的必要内容。仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "high",
    "location": "缺少章节或位置描述",
    "description": "具体缺少什么内容",
    "suggestion": "建议补充哪些内容",
    "evidence": null,
    "auto_fixable": false
  }
]
如无问题，返回空数组 []。
```

- [ ] **Step 4: Create `config/prompts/review/consistency.md`**

```
你是竞标文件校核专家。请检查以下竞标文件的**一致性**，寻找前后矛盾的数字、日期、名称、承诺等。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 竞标文件内容
{{ bid_text }}

## 任务
找出文件中前后矛盾、不一致的内容（如：同一指标在不同章节数值不同，同一人员姓名拼写不统一等）。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "medium",
    "location": "章节名称 > 段落描述",
    "description": "具体矛盾内容描述",
    "suggestion": "建议如何统一",
    "evidence": "摘录矛盾的原文片段",
    "auto_fixable": true
  }
]
如无问题，返回空数组 []。
```

- [ ] **Step 5: Create `config/prompts/review/compliance.md`**

```
你是竞标文件校核专家。请检查以下竞标文件是否**符合校核规则**的各项要求。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 校核规则（招标要求）
{{ review_rules if review_rules else "请检查是否满足常规招标合规要求。" }}

## 竞标文件内容
{{ bid_text }}

## 任务
逐条对照校核规则，找出不符合要求的内容。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "high",
    "location": "章节名称 > 段落描述",
    "description": "哪条规则未满足，具体表现是什么",
    "suggestion": "如何修改以满足规则",
    "evidence": null,
    "auto_fixable": true
  }
]
如无问题，返回空数组 []。
```

- [ ] **Step 6: Create `config/prompts/review/evidence.md`**

```
你是竞标文件校核专家。请检查竞标文件中的关键主张是否有充分**证据支撑**。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 竞标文件内容
{{ bid_text }}

## 知识库参考资料
{% for chunk in evidence_chunks %}
【来源：{{ chunk.source_file }}】
{{ chunk.content }}

{% endfor %}
{% if not evidence_chunks %}（知识库为空，请根据文件内容判断主张是否可能缺乏依据）{% endif %}

## 任务
找出文件中缺少证据支撑、可能被质疑的关键主张（特别是资质、业绩、技术指标等）。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "medium",
    "location": "章节名称 > 段落描述",
    "description": "哪个主张缺乏证据",
    "suggestion": "需要补充哪类证明材料",
    "evidence": "相关知识库摘录（如有）",
    "auto_fixable": false
  }
]
如无问题，返回空数组 []。
```

- [ ] **Step 7: Create `config/prompts/review/format.md`**

```
你是竞标文件校核专家。请检查以下竞标文件的**格式与结构**是否规范。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 竞标文件内容
{{ bid_text }}

## 任务
检查文件格式问题，包括：标题层级是否清晰、章节编号是否连续、表格是否完整、关键信息格式是否规范（日期、金额、百分比等）。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "low",
    "location": "章节名称 > 位置描述",
    "description": "具体格式问题",
    "suggestion": "建议的正确格式",
    "evidence": null,
    "auto_fixable": true
  }
]
如无问题，返回空数组 []。
```

- [ ] **Step 8: Create `config/prompts/review/fatal_risk.md`**

```
你是竞标文件校核专家。请检查以下竞标文件是否存在**废标风险**——即可能导致直接废标或被取消资格的严重问题。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 校核规则
{{ review_rules if review_rules else "常见废标原因：资质证书未提供、签字盖章缺失、超出截止日期、报价未填写、响应偏离实质性条款等。" }}

## 竞标文件内容
{{ bid_text }}

## 任务
重点检查是否存在任何可能导致废标的问题。这类问题必须立即修复。
仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "severity": "fatal",
    "location": "章节名称 > 位置描述",
    "description": "废标风险的具体描述",
    "suggestion": "必须立即采取的修复措施",
    "evidence": null,
    "auto_fixable": false
  }
]
如无废标风险，返回空数组 []。
```

- [ ] **Step 9: Run prompt tests to verify they pass**

```
pytest tests/unit/test_prompts.py::test_review_prompt_templates_exist tests/unit/test_prompts.py::test_review_prompts_render_without_error -v
```
Expected: PASS (both tests)

- [ ] **Step 10: Commit**

```bash
git add config/prompts/review/ tests/unit/test_prompts.py
git commit -m "feat: add 6 review checker prompt templates"
```

---

### Task 3: Implement Workflow B (`review_bid_doc.py`)

**Files:**
- Create: `backend/workflows/review_bid_doc.py`

- [ ] **Step 1: Write the failing integration tests**

Create `tests/integration/test_review_workflow.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```
pytest tests/integration/test_review_workflow.py -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.workflows.review_bid_doc'`

- [ ] **Step 3: Create `backend/workflows/review_bid_doc.py`**

```python
"""Workflow B: review_bid_doc LangGraph StateGraph.

设计原则：
- 运行时依赖（llm, embedder）通过闭包捕获，不进入 state
- bid_text 在 load_inputs 节点提取后存入 state，供 run_checkers 读取
- 6 个检查器通过 asyncio.gather 并行执行
- review_rules 文本由调用方预加载，放入初始 state
- _PROMPT_DIR 使用 __file__ 绝对路径，避免 cwd 依赖
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from backend.models.project import ProjectProfile
from backend.models.review import (
    IssueSeverity, IssueCategory, ReviewIssue, ReviewReport,
)
from backend.models.workflow import ReviewBidDocState

logger = logging.getLogger(__name__)

# Anchored to this file so prompt lookup is cwd-independent
_PROMPT_DIR = Path(__file__).parent.parent.parent / "config" / "prompts" / "review"

_SEVERITY_ORDER = {
    IssueSeverity.FATAL: 0,
    IssueSeverity.HIGH: 1,
    IssueSeverity.MEDIUM: 2,
    IssueSeverity.LOW: 3,
}

_CHECKER_CONFIGS = [
    ("completeness", IssueCategory.COMPLETENESS),
    ("consistency",  IssueCategory.CONSISTENCY),
    ("compliance",   IssueCategory.COMPLIANCE),
    ("evidence",     IssueCategory.EVIDENCE),
    ("format",       IssueCategory.FORMAT),
    ("fatal_risk",   IssueCategory.FATAL_RISK),
]


def _parse_issues(response: str, category: IssueCategory) -> list[ReviewIssue]:
    """LLM 响应中提取 JSON 数组并解析为 ReviewIssue 列表。"""
    match = re.search(r"\[.*?\]", response, re.DOTALL)
    if not match:
        return []
    try:
        items = json.loads(match.group())
    except json.JSONDecodeError:
        logger.warning("JSON 解析失败，category=%s，响应片段: %s", category, response[:200])
        return []
    issues = []
    for item in items:
        try:
            issues.append(ReviewIssue(
                issue_id=str(uuid.uuid4()),
                severity=IssueSeverity(item.get("severity", "medium")),
                category=category,
                location=item.get("location", "未知位置"),
                description=item.get("description", ""),
                evidence=item.get("evidence"),
                suggestion=item.get("suggestion", ""),
                auto_fixable=bool(item.get("auto_fixable", False)),
            ))
        except Exception as exc:
            logger.warning("解析单条 issue 失败: %s，原始数据: %s", exc, item)
    return issues


async def _run_single_checker(
    checker_name: str,
    category: IssueCategory,
    bid_text: str,
    review_rules: str,
    rag_store: Any,
    llm: Any,
    profile: ProjectProfile,
) -> list[ReviewIssue]:
    """执行单个检查器并返回 ReviewIssue 列表。"""
    from jinja2 import Template

    tmpl_path = _PROMPT_DIR / f"{checker_name}.md"
    if not tmpl_path.exists():
        logger.warning("检查器模板不存在: %s", tmpl_path)
        return []

    tmpl = Template(tmpl_path.read_text(encoding="utf-8"))

    if checker_name == "evidence" and rag_store is not None:
        evidence = rag_store.retrieve(query=bid_text[:500], top_k=6, rerank_top_n=3)
    else:
        evidence = []

    prompt = tmpl.render(
        bid_text=bid_text,
        review_rules=review_rules,
        project_name=profile.project_name,
        bidder_name=profile.bidder_name,
        tender_org=profile.tender_org,
        evidence_chunks=evidence,
    )

    try:
        response = await llm.chat(
            [{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        return _parse_issues(response, category)
    except Exception as exc:
        logger.error("检查器 %s 失败: %s", checker_name, exc)
        return []


# ── Node factories ────────────────────────────────────────────────────────────


def _make_load_inputs_node():
    async def load_inputs_node(state: ReviewBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        bid_path = Path(state["bid_file_path"])
        from docx import Document
        doc = Document(str(bid_path))
        bid_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        logs = list(state.get("logs", []))
        logs.append(f"已加载竞标文件，共 {len(bid_text)} 字符")
        return {"bid_text": bid_text, "progress": 10, "logs": logs}
    return load_inputs_node


def _make_load_rag_node(embedder: Any, reranker: Optional[Any],
                        workspace: Path, store_holder: dict):
    from backend.tools.rag_tools import RAGStore

    async def load_rag_node(state: ReviewBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        store = RAGStore(
            index_dir=workspace / "vector_store",
            embedder=embedder,
            reranker=reranker,
        )
        logs = list(state.get("logs", []))
        if store.is_built():
            store.load()
            store_holder["rag_store"] = store
            logs.append("已加载知识库索引")
        else:
            logs.append("警告：知识库索引不存在，证据检查将不使用 RAG")
        return {"progress": 20, "logs": logs}
    return load_rag_node


def _make_run_checkers_node(llm: Any, store_holder: dict):
    async def run_checkers_node(state: ReviewBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        bid_text = state.get("bid_text") or ""
        review_rules = state.get("review_rules") or ""
        profile = state["project_profile"]
        rag_store = store_holder.get("rag_store")

        coros = [
            _run_single_checker(name, cat, bid_text, review_rules, rag_store, llm, profile)
            for name, cat in _CHECKER_CONFIGS
        ]
        results = await asyncio.gather(*coros, return_exceptions=True)

        all_issues: list[ReviewIssue] = []
        for result in results:
            if isinstance(result, list):
                all_issues.extend(result)
            elif isinstance(result, Exception):
                logger.error("检查器异常: %s", result)

        logs = list(state.get("logs", []))
        logs.append(f"6 个检查器完成，共发现 {len(all_issues)} 个原始问题")
        return {"all_issues": all_issues, "progress": 70, "logs": logs}
    return run_checkers_node


def _make_aggregate_issues_node():
    async def aggregate_issues_node(state: ReviewBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        raw: list[ReviewIssue] = state.get("all_issues") or []

        seen: set[tuple] = set()
        deduped: list[ReviewIssue] = []
        for issue in raw:
            key = (issue.location, issue.category)
            if key not in seen:
                seen.add(key)
                deduped.append(issue)

        deduped.sort(key=lambda i: _SEVERITY_ORDER.get(i.severity, 99))

        summary: dict[IssueSeverity, int] = {sev: 0 for sev in IssueSeverity}
        for issue in deduped:
            summary[issue.severity] = summary.get(issue.severity, 0) + 1

        fatal = summary.get(IssueSeverity.FATAL, 0)
        high = summary.get(IssueSeverity.HIGH, 0)
        medium = summary.get(IssueSeverity.MEDIUM, 0)
        low = summary.get(IssueSeverity.LOW, 0)
        pass_rate = max(0.0, 100.0 - fatal * 20 - high * 10 - medium * 5 - low * 2)

        report = ReviewReport(
            report_id=str(uuid.uuid4()),
            bid_file=state["bid_file_path"],
            created_at=datetime.utcnow(),
            issues=deduped,
            summary=summary,
            fatal_count=fatal,
            pass_rate=round(pass_rate, 1),
        )
        logs = list(state.get("logs", []))
        logs.append(
            f"问题汇总：fatal={fatal}, high={high}, medium={medium}, low={low}，"
            f"通过率={pass_rate:.1f}%"
        )
        return {"review_report": report, "progress": 85, "logs": logs}
    return aggregate_issues_node


def _make_write_reports_node(workspace: Path):
    from backend.tools.review_output import write_review_report_json, write_review_report_md

    async def write_reports_node(state: ReviewBidDocState) -> dict:
        report = state["review_report"]
        json_path = workspace / "outputs" / "review_report.json"
        md_path = workspace / "outputs" / "review_report.md"
        write_review_report_json(report, json_path)
        write_review_report_md(report, md_path)
        logs = list(state.get("logs", []))
        logs.append(f"校核报告已写入：{json_path}")
        return {
            "output_report_json": str(json_path),
            "output_report_md": str(md_path),
            "status": "completed",
            "progress": 100,
            "logs": logs,
        }
    return write_reports_node


# ── Graph builder ─────────────────────────────────────────────────────────────


def build_review_workflow_graph(
    workspace: Path,
    llm_client: Any,
    embedder: Any,
    reranker: Optional[Any] = None,
) -> Any:
    """构建并编译 Workflow B LangGraph StateGraph。"""
    store_holder: dict = {}

    graph: StateGraph = StateGraph(ReviewBidDocState)
    graph.add_node("load_inputs",      _make_load_inputs_node())
    graph.add_node("load_rag",         _make_load_rag_node(embedder, reranker, workspace, store_holder))
    graph.add_node("run_checkers",     _make_run_checkers_node(llm_client, store_holder))
    graph.add_node("aggregate_issues", _make_aggregate_issues_node())
    graph.add_node("write_reports",    _make_write_reports_node(workspace))

    graph.set_entry_point("load_inputs")
    for src, dst in [
        ("load_inputs",      "load_rag"),
        ("load_rag",         "run_checkers"),
        ("run_checkers",     "aggregate_issues"),
        ("aggregate_issues", "write_reports"),
        ("write_reports",    END),
    ]:
        graph.add_edge(src, dst)

    return graph.compile()


async def run_review_workflow(
    task_id: str,
    project_profile: ProjectProfile,
    bid_file_path: Path,
    workspace: Path,
    llm_client: Any,
    embedder: Any,
    review_rules_text: str = "",
    reranker: Optional[Any] = None,
) -> ReviewBidDocState:
    """运行 Workflow B，返回最终 state。"""
    app = build_review_workflow_graph(
        workspace=workspace,
        llm_client=llm_client,
        embedder=embedder,
        reranker=reranker,
    )
    initial_state: ReviewBidDocState = {
        "task_id": task_id,
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": False,
        "bid_file_path": str(bid_file_path),
        "bid_text": None,
        "review_rules": review_rules_text,
        "all_issues": [],
        "review_report": None,
        "output_report_json": None,
        "output_report_md": None,
    }
    try:
        return await app.ainvoke(initial_state)
    except Exception as e:
        logger.error("Workflow B 失败: %s", e, exc_info=True)
        return {**initial_state, "status": "failed", "error": str(e)}
```

- [ ] **Step 4: Run tests — will still fail (review_output not yet created)**

```
pytest tests/integration/test_review_workflow.py -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.tools.review_output'`

- [ ] **Step 5: Commit skeleton**

```bash
git add backend/workflows/review_bid_doc.py tests/integration/test_review_workflow.py
git commit -m "feat: Workflow B review_bid_doc skeleton (review_output pending)"
```

---

## Chunk 2: Review Output Tools + API Endpoints + Tests

### Task 4: Implement `backend/tools/review_output.py`

**Files:**
- Create: `backend/tools/review_output.py`
- Create: `tests/unit/test_review_output.py`

- [ ] **Step 1: Write the failing unit tests**

Create `tests/unit/test_review_output.py`:

```python
"""review_output 工具单元测试。"""

import json
import uuid
from datetime import datetime
from pathlib import Path

import pytest

from backend.models.review import (
    IssueSeverity, IssueCategory, ReviewIssue, ReviewReport,
)


def _make_report(issues=None) -> ReviewReport:
    if issues is None:
        issues = [
            ReviewIssue(
                issue_id=str(uuid.uuid4()),
                severity=IssueSeverity.HIGH,
                category=IssueCategory.COMPLETENESS,
                location="第3章 > 第1段",
                description="缺少技术方案详细说明",
                suggestion="补充系统架构图和技术路线",
                auto_fixable=True,
            ),
            ReviewIssue(
                issue_id=str(uuid.uuid4()),
                severity=IssueSeverity.FATAL,
                category=IssueCategory.FATAL_RISK,
                location="资质证明章节",
                description="营业执照副本未附",
                suggestion="立即附上营业执照副本扫描件",
                auto_fixable=False,
            ),
        ]
    summary = {sev: 0 for sev in IssueSeverity}
    for issue in issues:
        summary[issue.severity] += 1
    fatal = summary.get(IssueSeverity.FATAL, 0)
    return ReviewReport(
        report_id=str(uuid.uuid4()),
        bid_file="/workspace/test/inputs/bid.docx",
        created_at=datetime(2026, 3, 12, 10, 0, 0),
        issues=issues,
        summary=summary,
        fatal_count=fatal,
        pass_rate=70.0,
    )


def test_write_review_report_json_creates_file(tmp_path):
    from backend.tools.review_output import write_review_report_json
    report = _make_report()
    out = tmp_path / "review_report.json"
    write_review_report_json(report, out)
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["fatal_count"] == 1
    assert len(data["issues"]) == 2
    assert data["pass_rate"] == 70.0


def test_write_review_report_json_issue_fields(tmp_path):
    from backend.tools.review_output import write_review_report_json
    report = _make_report()
    out = tmp_path / "review_report.json"
    write_review_report_json(report, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    issue = data["issues"][0]
    for field in ("issue_id", "severity", "category", "location", "description", "suggestion"):
        assert field in issue, f"Missing field: {field}"


def test_write_review_report_md_creates_file(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    assert out.exists()


def test_write_review_report_md_contains_issues(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    content = out.read_text(encoding="utf-8")
    assert "缺少技术方案详细说明" in content
    assert "营业执照副本未附" in content
    assert "FATAL" in content or "fatal" in content


def test_write_review_report_md_summary_table(tmp_path):
    from backend.tools.review_output import write_review_report_md
    report = _make_report()
    out = tmp_path / "review_report.md"
    write_review_report_md(report, out)
    content = out.read_text(encoding="utf-8")
    assert "通过率" in content
    assert "|" in content  # markdown table present


def test_write_review_report_empty_issues(tmp_path):
    from backend.tools.review_output import write_review_report_json, write_review_report_md
    report = _make_report(issues=[])
    json_out = tmp_path / "review_report.json"
    md_out = tmp_path / "review_report.md"
    write_review_report_json(report, json_out)
    write_review_report_md(report, md_out)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["issues"] == []
    assert json_out.exists() and md_out.exists()
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/unit/test_review_output.py -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.tools.review_output'`

- [ ] **Step 3: Create `backend/tools/review_output.py`**

```python
"""校核报告输出工具：写入 JSON 和 Markdown 格式。"""

from __future__ import annotations

import json
from pathlib import Path

from backend.models.review import IssueSeverity, ReviewReport


def write_review_report_json(report: ReviewReport, output_path: Path) -> None:
    """将 ReviewReport 序列化为 JSON 文件。"""
    data = report.model_dump(mode="json")
    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def write_review_report_md(report: ReviewReport, output_path: Path) -> None:
    """将 ReviewReport 渲染为 Markdown 报告。"""
    lines: list[str] = [
        "# 竞标文件校核报告",
        "",
        f"**报告ID：** {report.report_id}",
        f"**校核文件：** {report.bid_file}",
        f"**生成时间：** {report.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
        f"**通过率：** {report.pass_rate:.1f}%",
        f"**废标风险数：** {report.fatal_count}",
        "",
        "## 问题概览",
        "",
        "| 严重度 | 数量 |",
        "|--------|------|",
    ]
    for sev in [IssueSeverity.FATAL, IssueSeverity.HIGH, IssueSeverity.MEDIUM, IssueSeverity.LOW]:
        count = report.summary.get(sev, 0)
        lines.append(f"| {sev.value} | {count} |")

    lines.extend(["", "## 问题详情", ""])

    if not report.issues:
        lines.append("*未发现问题。*")
    else:
        for idx, issue in enumerate(report.issues, 1):
            lines.extend([
                f"### {idx}. [{issue.severity.value.upper()}] {issue.location}",
                "",
                f"- **分类：** {issue.category.value}",
                f"- **描述：** {issue.description}",
                f"- **建议：** {issue.suggestion}",
            ])
            if issue.evidence:
                lines.append(f"- **证据：** {issue.evidence}")
            lines.append(f"- **可自动修复：** {'是' if issue.auto_fixable else '否'}")
            lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
```

- [ ] **Step 4: Run unit tests to verify they pass**

```
pytest tests/unit/test_review_output.py -v
```
Expected: All 6 tests PASS

- [ ] **Step 5: Run integration tests (now review_output exists)**

```
pytest tests/integration/test_review_workflow.py -v
```
Expected: All 3 tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/tools/review_output.py tests/unit/test_review_output.py
git commit -m "feat: review output tools (JSON + Markdown report writers)"
```

---

### Task 5: Add Review and Rewrite API Endpoints

**Files:**
- Modify: `backend/api/v1/tasks.py`

**Note:** `ReviewRequest` (lines 30–33) already exists from Phase 1 — do NOT add it again.
The existing definition `ReviewRequest(bid_file, review_rules_file, options)` is exactly what `trigger_review` needs.
Only `RewriteRequest` is new.

**Note:** `asyncio` is already imported at line 5 of `tasks.py` — no duplicate import needed.

**Note:** `_run_review` and `_run_rewrite` follow the same pattern as `_run_generate`: they call
`SessionLocal()` directly, bypassing FastAPI's `get_db`. This is intentional — they run as
background tasks after the HTTP response has been sent, so DI is unavailable. `get_settings()`
returns a module-level singleton and is safe to pass to background tasks.

- [ ] **Step 1: Write the failing API tests**

Add to `tests/integration/test_api.py`:

```python
def test_trigger_review_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_review", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/review/{project_id}",
        json={"bid_file": "bid_document.docx", "review_rules_file": "review_rules.md"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_review_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/review/nonexistent_project_id",
        json={"bid_file": "bid_document.docx"},
    )
    assert resp.status_code == 404


def test_trigger_rewrite_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_rewrite", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/rewrite/{project_id}",
        json={"section_id": "sec_001", "issue_ids": [], "bid_file": "bid_document.docx"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_rewrite_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/rewrite/nonexistent_project_id",
        json={"section_id": "s1", "issue_ids": []},
    )
    assert resp.status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/integration/test_api.py::test_trigger_review_creates_task tests/integration/test_api.py::test_trigger_rewrite_creates_task -v
```
Expected: FAIL — 404 Not Found (routes don't exist yet)

- [ ] **Step 3: Add `RewriteRequest` and background functions to `tasks.py`**

After the existing `PptRequest` class (~line 40), add `RewriteRequest`:

```python
class RewriteRequest(BaseModel):
    section_id: str
    issue_ids: list[str] = []
    bid_file: str = "bid_document.docx"
```

After the existing `_run_generate` function (before `@router.post("/generate/{project_id}")`), add `_run_review` and `_run_rewrite`:

```python
async def _run_review(task_id: str, project_id: str, req: ReviewRequest, settings):
    # asyncio already imported at module top
    from backend.db.database import SessionLocal
    from backend.tools.llm_client import build_embedder, build_llm_client
    from backend.workflows.review_bid_doc import run_review_workflow

    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        profile = ProjectProfile(**record.data)
        workspace = settings.workspace_for(project_id)
        bid_file_path = workspace / "inputs" / req.bid_file
        rules_path = workspace / "inputs" / req.review_rules_file
        review_rules_text = (
            rules_path.read_text(encoding="utf-8") if rules_path.exists() else ""
        )
        crud.update_task_status(db, task_id, status="running", progress=5, current_step="初始化")
    finally:
        db.close()

    llm = build_llm_client(settings)
    embedder = build_embedder(settings)

    db = SessionLocal()
    try:
        try:
            result = await run_review_workflow(
                task_id=task_id,
                project_profile=profile,
                bid_file_path=bid_file_path,
                workspace=workspace,
                llm_client=llm,
                embedder=embedder,
                review_rules_text=review_rules_text,
            )
            crud.update_task_status(
                db, task_id, status=result["status"],
                progress=result.get("progress", 100),
                result={
                    "output_report_json": result.get("output_report_json"),
                    "output_report_md": result.get("output_report_md"),
                },
            )
        except asyncio.CancelledError:
            crud.update_task_status(db, task_id, status="cancelled", progress=0)
        except Exception as e:
            crud.update_task_status(db, task_id, status="failed", error=str(e))
    finally:
        db.close()


async def _run_rewrite(task_id: str, project_id: str, req: RewriteRequest, settings):
    import re as _re
    from backend.db.database import SessionLocal
    from backend.models.generation import DraftSection
    from backend.models.review import ReviewReport
    from backend.tools.llm_client import build_embedder, build_llm_client
    from backend.tools.rag_tools import RAGStore
    from jinja2 import Template

    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        profile = ProjectProfile(**record.data)
        workspace = settings.workspace_for(project_id)
        crud.update_task_status(
            db, task_id, status="running", progress=10, current_step="加载章节草稿"
        )
    finally:
        db.close()

    try:
        draft_path = workspace / "drafts" / f"section_{req.section_id}.json"
        if not draft_path.exists():
            raise FileNotFoundError(f"找不到章节草稿: {draft_path}")
        draft = DraftSection.model_validate_json(draft_path.read_text(encoding="utf-8"))

        issues_for_rewrite = []
        report_path = workspace / "outputs" / "review_report.json"
        if report_path.exists() and req.issue_ids:
            saved_report = ReviewReport.model_validate_json(
                report_path.read_text(encoding="utf-8")
            )
            issue_id_set = set(req.issue_ids)
            issues_for_rewrite = [i for i in saved_report.issues if i.issue_id in issue_id_set]

        llm = build_llm_client(settings)
        embedder = build_embedder(settings)

        store = RAGStore(index_dir=workspace / "vector_store", embedder=embedder)
        evidence = []
        if store.is_built():
            store.load()
            evidence = store.retrieve(query=draft.title, top_k=6, rerank_top_n=3)

        # Anchored to __file__ to be cwd-independent
        prompt_path = (
            Path(__file__).parent.parent.parent
            / "config" / "prompts" / "generation" / "section_rewrite.md"
        )
        prompt = Template(prompt_path.read_text(encoding="utf-8")).render(
            section_title=draft.title,
            original_content=draft.content,
            issues=issues_for_rewrite,
            evidence_chunks=evidence,
        )
        new_content = await llm.chat([{"role": "user", "content": prompt}])

        unresolved = _re.findall(r"\[待确认[：:][^\]]*\]", new_content)
        updated_draft = DraftSection(
            section_id=draft.section_id,
            title=draft.title,
            content=new_content,
            evidence_refs=evidence,
            unresolved_items=unresolved,
            token_usage=len(new_content),
            status="rewrite_needed" if unresolved else "draft",
            error_message=None,
        )
        draft_path.write_text(updated_draft.model_dump_json(indent=2), encoding="utf-8")

        db = SessionLocal()
        try:
            crud.update_task_status(
                db, task_id, status="completed", progress=100,
                result={"section_id": req.section_id, "rewritten": True},
            )
        finally:
            db.close()

    except asyncio.CancelledError:
        db2 = SessionLocal()
        try:
            crud.update_task_status(db2, task_id, status="cancelled", progress=0)
        finally:
            db2.close()
    except Exception as e:
        db2 = SessionLocal()
        try:
            crud.update_task_status(db2, task_id, status="failed", error=str(e))
        finally:
            db2.close()
```

- [ ] **Step 4: Add route handlers at the end of `tasks.py` (after `cancel_task`)**

```python
@router.post("/review/{project_id}")
async def trigger_review(
    project_id: str,
    req: ReviewRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    task_id = str(uuid.uuid4())
    crud.create_task(db, task_id=task_id, project_id=project_id, workflow="review_bid_doc")
    background_tasks.add_task(_run_review, task_id, project_id, req, settings)
    return {"success": True, "data": {"task_id": task_id}, "message": "校核任务已启动"}


@router.post("/rewrite/{project_id}")
async def trigger_rewrite(
    project_id: str,
    req: RewriteRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    task_id = str(uuid.uuid4())
    crud.create_task(db, task_id=task_id, project_id=project_id, workflow="rewrite_section")
    background_tasks.add_task(_run_rewrite, task_id, project_id, req, settings)
    return {"success": True, "data": {"task_id": task_id}, "message": "重写任务已启动"}
```

- [ ] **Step 5: Run all API tests**

```
pytest tests/integration/test_api.py -v
```
Expected: All tests PASS (including the 4 new review/rewrite tests)

- [ ] **Step 6: Commit**

```bash
git add backend/api/v1/tasks.py tests/integration/test_api.py
git commit -m "feat: add review and rewrite task trigger API endpoints"
```

---

### Task 6: Full Test Suite Verification

- [ ] **Step 1: Run the complete test suite**

```
pytest tests/ -v --tb=short
```
Expected: All tests PASS

- [ ] **Step 2: Check coverage**

```
pytest tests/ --cov=backend --cov=config --cov-report=term-missing
```
Expected: Coverage ≥ 80% (required minimum per project testing rules; Phase 1 achieved 76% — the new unit tests for `review_output` and integration tests for Workflow B + API should push this above 80%)

- [ ] **Step 3: Tag the release**

```bash
git add .
git commit -m "test: Phase 2 full test suite verified"
git tag v0.2.0-phase2
```

---

## Summary

Phase 2 adds Workflow B and wires it into the API:

| Component | Files | Description |
|-----------|-------|-------------|
| State model update | `backend/models/workflow.py` | `bid_text: Optional[str]` field in `ReviewBidDocState` |
| Review prompts | `config/prompts/review/*.md` | 6 Jinja2 prompt templates (JSON-output format) |
| Workflow B | `backend/workflows/review_bid_doc.py` | 5-node LangGraph + 6 parallel checkers via `asyncio.gather` |
| Output tools | `backend/tools/review_output.py` | JSON + Markdown report serializers |
| API endpoints | `backend/api/v1/tasks.py` | `POST /review/{id}`, `POST /rewrite/{id}` |
| Tests | `tests/unit/test_review_output.py`, `tests/integration/test_review_workflow.py`, `tests/integration/test_api.py` | 13 new tests covering unit, workflow end-to-end, cancellation, and API |
