# Phase 3: PPT Workflow + React Frontend Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Workflow C (`bid_to_ppt`) — a 5-node LangGraph pipeline that converts a bid document into a PPT presentation — plus a React + Vite + Ant Design frontend with 5 pages.

**Architecture:** Workflow C mirrors Workflow A/B's closure-injection pattern. A `load_inputs` node extracts bid text and PPT template layout names; an `extract_outline` node calls LLM to generate `list[SlideSpec]`; a `map_to_layout` node fuzzy-matches layout names against the template; a `render_slides` node uses python-pptx to build and save the .pptx file; a `write_outputs` node saves the JSON outline. The frontend is a single-page React app with Zustand store, React Router v6 routing, and Axios API calls.

**Tech Stack:** Python 3.11, FastAPI, LangGraph 0.2.x, python-pptx, python-docx, Jinja2, pytest, pytest-asyncio (backend); React 18, TypeScript, Vite 6, Ant Design 5, Zustand 5, Axios, React Router 6 (frontend)

**Known limitations:**
- `_run_ppt` follows the same `SessionLocal()` pattern as `_run_review`/`_run_rewrite`: bypasses FastAPI DI, so the API test only asserts endpoint response, not background task completion. Same None-guard pattern as Phase 2.
- Frontend has no backend-integrated E2E tests (scope: `npm run build` passes + manual smoke test).
- python-pptx layout placeholder availability varies by template; `render_slides` gracefully skips unavailable placeholders.

---

## File Map

### Chunk 1: Backend

| Action | Path | Responsibility |
|--------|------|----------------|
| Modify | `backend/models/workflow.py` | Add `bid_text: Optional[str]` + `available_layouts: list[str]` to `BidToPptState` |
| Create | `config/prompts/ppt/outline_extract.md` | Jinja2 prompt for PPT outline extraction (JSON output) |
| Create | `backend/workflows/bid_to_ppt.py` | Workflow C: 5 nodes + `_parse_slide_specs` + `_best_layout_match` |
| Modify | `backend/api/v1/tasks.py` | Add `_run_ppt` background func + `POST /ppt/{project_id}` route |
| Create | `tests/integration/test_ppt_workflow.py` | Integration tests for Workflow C (3 tests) |
| Modify | `tests/unit/test_models.py` | Add `test_bid_to_ppt_state_has_bid_text_and_layouts` |
| Modify | `tests/unit/test_prompts.py` | Add `test_ppt_prompt_exists` + `test_ppt_prompt_renders` |
| Modify | `tests/integration/test_api.py` | Add `test_trigger_ppt_creates_task` + `test_trigger_ppt_404` |

### Chunk 2: Frontend

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `frontend/package.json` | React 18, Vite 6, Ant Design 5, Zustand 5, Axios, React Router 6 |
| Create | `frontend/vite.config.ts` | Vite config + `/api` proxy to `http://localhost:8000` |
| Create | `frontend/tsconfig.json` | TypeScript config |
| Create | `frontend/tsconfig.node.json` | TypeScript config for Vite config file |
| Create | `frontend/index.html` | HTML entry point |
| Create | `frontend/src/types/index.ts` | All TypeScript interfaces mirroring backend Pydantic models |
| Create | `frontend/src/api/client.ts` | Axios instance with base URL |
| Create | `frontend/src/api/projects.ts` | Project CRUD API calls |
| Create | `frontend/src/api/tasks.ts` | Task trigger + status API calls |
| Create | `frontend/src/api/files.ts` | File upload + download API calls |
| Create | `frontend/src/api/rag.ts` | RAG ingest + status API calls |
| Create | `frontend/src/store/projectStore.ts` | Zustand store: current project + project list |
| Create | `frontend/src/hooks/useProject.ts` | Load + set current project |
| Create | `frontend/src/hooks/useTaskProgress.ts` | WebSocket-based real-time task progress |
| Create | `frontend/src/components/Layout.tsx` | App shell with sidebar navigation |
| Create | `frontend/src/components/StatusBadge.tsx` | Ant Design Tag for task status |
| Create | `frontend/src/components/FileUploader.tsx` | Ant Design Upload wrapper |
| Create | `frontend/src/components/ProgressPanel.tsx` | Progress bar + log panel |
| Create | `frontend/src/components/ReviewIssueTable.tsx` | Ant Design Table for review issues |
| Create | `frontend/src/pages/ProjectCreate.tsx` | Create project form page |
| Create | `frontend/src/pages/FileUpload.tsx` | Upload project files page |
| Create | `frontend/src/pages/TaskExecute.tsx` | Trigger workflows + live progress page |
| Create | `frontend/src/pages/ResultDownload.tsx` | Download output files page |
| Create | `frontend/src/pages/ReviewReport.tsx` | Review report viewer page |
| Create | `frontend/src/App.tsx` | React Router v6 routes + Layout wrapper |
| Create | `frontend/src/main.tsx` | React app entry point |

---

## Chunk 1: Backend — Workflow C + PPT API

### Task 1: Update BidToPptState

**Files:**
- Modify: `backend/models/workflow.py`
- Modify: `tests/unit/test_models.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_models.py`:

```python
def test_bid_to_ppt_state_has_bid_text_and_layouts():
    from backend.models.workflow import BidToPptState
    import typing
    hints = typing.get_type_hints(BidToPptState)
    assert "bid_text" in hints, "bid_text field missing"
    assert "available_layouts" in hints, "available_layouts field missing"
```

- [ ] **Step 2: Run test to verify it fails**

```
pytest tests/unit/test_models.py::test_bid_to_ppt_state_has_bid_text_and_layouts -v
```
Expected: FAIL — `AssertionError: bid_text field missing`

- [ ] **Step 3: Add fields to BidToPptState**

In `backend/models/workflow.py`, change `BidToPptState` from:
```python
class BidToPptState(BaseWorkflowState):
    bid_file_path: str
    ppt_template_path: str
    page_limit: int
    slide_specs: list[SlideSpec]
    output_pptx_path: Optional[str]
    ppt_outline: Optional[dict]
```
to:
```python
class BidToPptState(BaseWorkflowState):
    bid_file_path: str
    ppt_template_path: str
    page_limit: int
    bid_text: Optional[str]
    available_layouts: list[str]
    slide_specs: list[SlideSpec]
    output_pptx_path: Optional[str]
    ppt_outline: Optional[dict]
```

- [ ] **Step 4: Run test to verify it passes**

```
pytest tests/unit/test_models.py::test_bid_to_ppt_state_has_bid_text_and_layouts -v
```
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/models/workflow.py tests/unit/test_models.py
git commit -m "feat: add bid_text and available_layouts fields to BidToPptState"
```

---

### Task 2: PPT Prompt Template

**Files:**
- Create: `config/prompts/ppt/outline_extract.md`
- Modify: `tests/unit/test_prompts.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_prompts.py`:

```python
def test_ppt_prompt_exists():
    from pathlib import Path
    ppt_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "ppt"
    assert (ppt_dir / "outline_extract.md").exists(), "Missing: outline_extract.md"

def test_ppt_prompt_renders():
    from pathlib import Path
    from jinja2 import Template
    ppt_dir = Path(__file__).parent.parent.parent / "config" / "prompts" / "ppt"
    tmpl = Template((ppt_dir / "outline_extract.md").read_text(encoding="utf-8"))
    rendered = tmpl.render(
        bid_text="本项目旨在构建智慧园区。",
        project_name="智慧园区",
        bidder_name="科技公司",
        tender_org="某市政府",
        page_limit=10,
        layout_names=["Title Slide", "Title and Content", "Blank"],
    )
    assert len(rendered) > 50
    assert "智慧园区" in rendered
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/unit/test_prompts.py::test_ppt_prompt_exists -v
```
Expected: FAIL — `AssertionError: Missing: outline_extract.md`

- [ ] **Step 3: Create directory and prompt file**

```bash
mkdir -p config/prompts/ppt
```

Create `config/prompts/ppt/outline_extract.md`:

```
你是PPT汇报专家。请从以下竞标文件中提取汇报PPT的大纲，生成 {{ page_limit }} 页以内的幻灯片规格。

## 项目信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}

## 可用幻灯片版式（layout_name 必须从以下列表中选择）
{{ layout_names | join("、") }}

## 竞标文件内容
{{ bid_text }}

## 任务
从竞标文件中提取适合汇报展示的关键内容，生成PPT大纲。要求：
- 第一页为封面（使用封面版式），最后一页为致谢
- 每页3-5个要点，简洁明了
- 总页数不超过 {{ page_limit }} 页
- layout_name 必须从上方版式列表中选择

仅返回 JSON 数组（无其他文字），格式如下：
[
  {
    "slide_index": 0,
    "layout_name": "从版式列表中选择",
    "title": "幻灯片标题",
    "body_points": ["要点1", "要点2", "要点3"],
    "has_table": false,
    "table_data": null,
    "speaker_notes": "演讲者备注（可留空）",
    "source_section_id": "slide_0"
  }
]
slide_index 从0开始递增，source_section_id 格式为 "slide_{slide_index}"。
```

- [ ] **Step 4: Run tests to verify they pass**

```
pytest tests/unit/test_prompts.py::test_ppt_prompt_exists tests/unit/test_prompts.py::test_ppt_prompt_renders -v
```
Expected: Both PASS

- [ ] **Step 5: Commit**

```bash
git add config/prompts/ppt/ tests/unit/test_prompts.py
git commit -m "feat: add PPT outline extraction prompt template"
```

---

### Task 3: Implement Workflow C (`bid_to_ppt.py`)

**Files:**
- Create: `backend/workflows/bid_to_ppt.py`
- Create: `tests/integration/test_ppt_workflow.py`

- [ ] **Step 1: Write the failing integration tests**

Create `tests/integration/test_ppt_workflow.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/integration/test_ppt_workflow.py -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.workflows.bid_to_ppt'`

- [ ] **Step 3: Create `backend/workflows/bid_to_ppt.py`**

```python
"""Workflow C: bid_to_ppt LangGraph StateGraph.

设计原则：
- llm 通过闭包捕获，不进入 state
- bid_text / available_layouts 在 load_inputs 节点提取后存入 state
- render_slides 节点直接保存 .pptx 文件，不经由 state 传递 Presentation 对象
- _PROMPT_DIR 使用 __file__ 绝对路径，避免 cwd 依赖
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from backend.models.ppt import SlideSpec
from backend.models.workflow import BidToPptState

logger = logging.getLogger(__name__)

_PROMPT_DIR = Path(__file__).parent.parent.parent / "config" / "prompts" / "ppt"


def _parse_slide_specs(response: str, page_limit: int) -> list[SlideSpec]:
    """Extract JSON array from LLM response and parse into SlideSpec list."""
    match = re.search(r"\[.*?\]", response, re.DOTALL)
    if not match:
        logger.warning("No JSON array found in LLM response: %s", response[:200])
        return []
    try:
        items = json.loads(match.group())
    except json.JSONDecodeError:
        logger.warning("JSON decode failed: %s", response[:200])
        return []
    specs: list[SlideSpec] = []
    for item in items[:page_limit]:
        try:
            item["slide_index"] = len(specs)
            item.setdefault("source_section_id", f"slide_{len(specs)}")
            specs.append(SlideSpec(**item))
        except Exception as exc:
            logger.warning("SlideSpec parse failed: %s, item: %s", exc, item)
    return specs


def _best_layout_match(layout_name: str, available: list[str]) -> str:
    """Fuzzy-match layout_name against available layout names (difflib)."""
    import difflib
    if not available:
        return layout_name
    if layout_name in available:
        return layout_name
    matches = difflib.get_close_matches(layout_name, available, n=1, cutoff=0.0)
    return matches[0] if matches else available[0]


# ── Node factories ─────────────────────────────────────────────────────────────


def _make_load_inputs_node():
    async def load_inputs_node(state: BidToPptState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        from docx import Document
        from pptx import Presentation as PptxPresentation

        bid_doc = Document(state["bid_file_path"])
        bid_text = "\n".join(p.text for p in bid_doc.paragraphs if p.text.strip())

        prs = PptxPresentation(state["ppt_template_path"])
        available_layouts = [layout.name for layout in prs.slide_layouts]

        logs = list(state.get("logs", []))
        logs.append(
            f"已加载竞标文件（{len(bid_text)} 字符），"
            f"PPT模板含 {len(available_layouts)} 个版式"
        )
        return {
            "bid_text": bid_text,
            "available_layouts": available_layouts,
            "progress": 20,
            "logs": logs,
        }
    return load_inputs_node


def _make_extract_outline_node(llm: Any):
    async def extract_outline_node(state: BidToPptState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        from jinja2 import Template

        tmpl_path = _PROMPT_DIR / "outline_extract.md"
        if not tmpl_path.exists():
            return {"status": "failed", "error": f"Prompt not found: {tmpl_path}"}

        tmpl = Template(tmpl_path.read_text(encoding="utf-8"))
        profile = state["project_profile"]
        prompt = tmpl.render(
            bid_text=(state.get("bid_text") or "")[:3000],
            project_name=profile.project_name,
            bidder_name=profile.bidder_name,
            tender_org=profile.tender_org,
            page_limit=state["page_limit"],
            layout_names=state.get("available_layouts", []),
        )

        try:
            response = await llm.chat(
                [{"role": "user", "content": prompt}],
                temperature=0.2,
            )
        except Exception as exc:
            logger.error("LLM call failed in extract_outline: %s", exc)
            return {"status": "failed", "error": str(exc)}

        slide_specs = _parse_slide_specs(response, state["page_limit"])
        logs = list(state.get("logs", []))
        logs.append(f"LLM 提取 PPT 大纲：{len(slide_specs)} 页")
        return {"slide_specs": slide_specs, "progress": 50, "logs": logs}
    return extract_outline_node


def _make_map_to_layout_node():
    async def map_to_layout_node(state: BidToPptState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        available = state.get("available_layouts", [])
        mapped = []
        for spec in state.get("slide_specs", []):
            best = _best_layout_match(spec.layout_name, available)
            mapped.append(SlideSpec(**{**spec.model_dump(), "layout_name": best}))
        logs = list(state.get("logs", []))
        logs.append(f"版式映射完成，共 {len(mapped)} 页")
        return {"slide_specs": mapped, "progress": 65, "logs": logs}
    return map_to_layout_node


def _make_render_slides_node(workspace: Path):
    async def render_slides_node(state: BidToPptState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        from pptx import Presentation as PptxPresentation

        prs = PptxPresentation(state["ppt_template_path"])
        layout_map = {layout.name: layout for layout in prs.slide_layouts}
        default_layout = prs.slide_layouts[0] if prs.slide_layouts else None

        for spec in state.get("slide_specs", []):
            layout = layout_map.get(spec.layout_name, default_layout)
            if layout is None:
                continue
            slide = prs.slides.add_slide(layout)

            # Fill title placeholder
            if slide.shapes.title:
                slide.shapes.title.text = spec.title

            # Fill body placeholder (idx=1 is standard body/content)
            body_ph = next(
                (ph for ph in slide.placeholders if ph.placeholder_format.idx == 1),
                None,
            )
            if body_ph is not None and spec.body_points:
                tf = body_ph.text_frame
                tf.clear()
                tf.text = spec.body_points[0]
                for point in spec.body_points[1:]:
                    para = tf.add_paragraph()
                    para.text = point

            # Speaker notes
            if spec.speaker_notes:
                slide.notes_slide.notes_text_frame.text = spec.speaker_notes

        pptx_path = workspace / "outputs" / "bid_briefing.pptx"
        prs.save(str(pptx_path))

        logs = list(state.get("logs", []))
        logs.append(
            f"PPT 已生成：{len(state.get('slide_specs', []))} 页，保存至 {pptx_path}"
        )
        return {"output_pptx_path": str(pptx_path), "progress": 90, "logs": logs}
    return render_slides_node


def _make_write_outputs_node(workspace: Path):
    async def write_outputs_node(state: BidToPptState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        outline_data = {
            "total_slides": len(state.get("slide_specs", [])),
            "slides": [s.model_dump() for s in state.get("slide_specs", [])],
        }
        json_path = workspace / "outputs" / "ppt_outline.json"
        json_path.write_text(
            json.dumps(outline_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        logs = list(state.get("logs", []))
        logs.append(f"PPT 大纲已写入：{json_path}")
        return {
            "ppt_outline": outline_data,
            "status": "completed",
            "progress": 100,
            "logs": logs,
        }
    return write_outputs_node


# ── Graph builder ──────────────────────────────────────────────────────────────


def build_ppt_workflow_graph(workspace: Path, llm_client: Any) -> Any:
    """Build and compile Workflow C LangGraph StateGraph."""
    graph: StateGraph = StateGraph(BidToPptState)
    graph.add_node("load_inputs",     _make_load_inputs_node())
    graph.add_node("extract_outline", _make_extract_outline_node(llm_client))
    graph.add_node("map_to_layout",   _make_map_to_layout_node())
    graph.add_node("render_slides",   _make_render_slides_node(workspace))
    graph.add_node("write_outputs",   _make_write_outputs_node(workspace))

    graph.set_entry_point("load_inputs")
    for src, dst in [
        ("load_inputs",     "extract_outline"),
        ("extract_outline", "map_to_layout"),
        ("map_to_layout",   "render_slides"),
        ("render_slides",   "write_outputs"),
        ("write_outputs",   END),
    ]:
        graph.add_edge(src, dst)

    return graph.compile()


async def run_ppt_workflow(
    task_id: str,
    project_profile,
    bid_file_path: Path,
    ppt_template_path: Path,
    workspace: Path,
    llm_client: Any,
    page_limit: int = 20,
) -> BidToPptState:
    """Run Workflow C, return final state."""
    app = build_ppt_workflow_graph(workspace=workspace, llm_client=llm_client)
    initial_state: BidToPptState = {
        "task_id": task_id,
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": False,
        "bid_file_path": str(bid_file_path),
        "ppt_template_path": str(ppt_template_path),
        "page_limit": page_limit,
        "bid_text": None,
        "available_layouts": [],
        "slide_specs": [],
        "output_pptx_path": None,
        "ppt_outline": None,
    }
    try:
        return await app.ainvoke(initial_state)
    except Exception as e:
        logger.error("Workflow C 失败: %s", e, exc_info=True)
        return {**initial_state, "status": "failed", "error": str(e)}
```

- [ ] **Step 4: Run integration tests to verify they pass**

```
pytest tests/integration/test_ppt_workflow.py -v
```
Expected: All 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/workflows/bid_to_ppt.py tests/integration/test_ppt_workflow.py
git commit -m "feat: Workflow C bid_to_ppt (5-node LangGraph pipeline)"
```

---

### Task 4: PPT API Endpoint

**Files:**
- Modify: `backend/api/v1/tasks.py`
- Modify: `tests/integration/test_api.py`

**Note:** `PptRequest` (lines 36-39) already exists — do NOT add it again. `asyncio` is already imported at line 5.

- [ ] **Step 1: Write the failing API tests**

Append to `tests/integration/test_api.py`:

```python
def test_trigger_ppt_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_ppt", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/ppt/{project_id}",
        json={"bid_file": "bid_document.docx", "ppt_template_file": "template.pptx", "page_limit": 15},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_ppt_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/ppt/nonexistent_project_id",
        json={"bid_file": "bid_document.docx"},
    )
    assert resp.status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/integration/test_api.py::test_trigger_ppt_creates_task tests/integration/test_api.py::test_trigger_ppt_404_unknown_project -v
```
Expected: FAIL — 404 (routes don't exist yet)

- [ ] **Step 3: Add `_run_ppt` background function to `tasks.py`**

After the existing `_run_rewrite` function (before `@router.post("/generate/{project_id}")`-equivalent placement), add:

```python
async def _run_ppt(task_id: str, project_id: str, req: PptRequest, settings):
    from backend.db.database import SessionLocal
    from backend.tools.llm_client import build_llm_client
    from backend.workflows.bid_to_ppt import run_ppt_workflow

    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        if record is None:
            crud.update_task_status(db, task_id, status="failed", error="项目不存在")
            return
        profile = ProjectProfile(**record.data)
        workspace = settings.workspace_for(project_id)
        bid_file_path = workspace / "inputs" / req.bid_file
        ppt_template_path = workspace / "inputs" / req.ppt_template_file
        crud.update_task_status(db, task_id, status="running", progress=5, current_step="初始化")
    finally:
        db.close()

    llm = build_llm_client(settings)

    db = SessionLocal()
    try:
        try:
            result = await run_ppt_workflow(
                task_id=task_id,
                project_profile=profile,
                bid_file_path=bid_file_path,
                ppt_template_path=ppt_template_path,
                workspace=workspace,
                llm_client=llm,
                page_limit=req.page_limit,
            )
            crud.update_task_status(
                db, task_id, status=result["status"],
                progress=result.get("progress", 100),
                result={"output_pptx": result.get("output_pptx_path")},
            )
        except asyncio.CancelledError:
            crud.update_task_status(db, task_id, status="cancelled", progress=0)
        except Exception as e:
            crud.update_task_status(db, task_id, status="failed", error=str(e))
    finally:
        db.close()
```

- [ ] **Step 4: Add route handler at the end of `tasks.py`**

After `trigger_rewrite`, add:

```python
@router.post("/ppt/{project_id}")
async def trigger_ppt(
    project_id: str,
    req: PptRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    task_id = str(uuid.uuid4())
    crud.create_task(db, task_id=task_id, project_id=project_id, workflow="bid_to_ppt")
    background_tasks.add_task(_run_ppt, task_id, project_id, req, settings)
    return {"success": True, "data": {"task_id": task_id}, "message": "PPT生成任务已启动"}
```

- [ ] **Step 5: Run all API tests**

```
pytest tests/integration/test_api.py -v
```
Expected: All tests PASS (including the 2 new PPT tests)

- [ ] **Step 6: Commit**

```bash
git add backend/api/v1/tasks.py tests/integration/test_api.py
git commit -m "feat: add PPT task trigger API endpoint (POST /tasks/ppt/{project_id})"
```

---

### Task 5: Backend Chunk 1 Verification

- [ ] **Step 1: Run the full test suite**

```
pytest tests/ -v --tb=short
```
Expected: All tests PASS (≥54 tests: 51 from Phase 2 + 5 new)

- [ ] **Step 2: Check coverage**

```
pytest tests/ --cov=backend --cov=config --cov-report=term-missing
```
Expected: Coverage ≥ 75% (maintained from Phase 2)

- [ ] **Step 3: Commit and tag Chunk 1**

```bash
git add .
git commit -m "test: Phase 3 backend verified (Workflow C + PPT API)"
git tag v0.3.0-phase3-backend
```

---

## Chunk 2: Frontend — React + Vite + Ant Design

### Task 6: Scaffold Frontend Project

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/index.html`

- [ ] **Step 1: Create `frontend/package.json`**

```json
{
  "name": "writing-agent-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "test": "vitest run"
  },
  "dependencies": {
    "@ant-design/icons": "^5.4.0",
    "antd": "^5.21.0",
    "axios": "^1.7.0",
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.26.0",
    "zustand": "^5.0.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "typescript": "^5.5.3",
    "vite": "^6.0.0",
    "vitest": "^2.1.0",
    "@testing-library/react": "^16.0.0",
    "@testing-library/jest-dom": "^6.4.0",
    "jsdom": "^25.0.0"
  }
}
```

- [ ] **Step 2: Create `frontend/vite.config.ts`**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
      },
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.ts'],
  },
})
```

- [ ] **Step 3: Create `frontend/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

- [ ] **Step 4: Create `frontend/tsconfig.node.json`**

```json
{
  "compilerOptions": {
    "composite": true,
    "skipLibCheck": true,
    "module": "ESNext",
    "moduleResolution": "bundler",
    "allowSyntheticDefaultImports": true
  },
  "include": ["vite.config.ts"]
}
```

- [ ] **Step 5: Create `frontend/index.html`**

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>辅助竞标 Agent</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 6: Run `npm install` to verify package.json is valid**

```bash
cd frontend && npm install
```
Expected: node_modules created, no errors

- [ ] **Step 7: Commit scaffold**

```bash
git add frontend/package.json frontend/vite.config.ts frontend/tsconfig.json frontend/tsconfig.node.json frontend/index.html frontend/package-lock.json
git commit -m "feat: scaffold React + Vite + Ant Design frontend"
```

---

### Task 7: Types + API Client

**Files:**
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/projects.ts`
- Create: `frontend/src/api/tasks.ts`
- Create: `frontend/src/api/files.ts`
- Create: `frontend/src/api/rag.ts`

- [ ] **Step 1: Create `frontend/src/types/index.ts`**

```typescript
// Mirrors backend Pydantic models

export interface ProjectProfile {
  project_id: string
  project_name: string
  bidder_name: string
  tender_org: string
  project_type: string
  budget?: number
  deadline?: string
  special_requirements: string[]
  metadata: Record<string, unknown>
}

export interface ApiResponse<T> {
  success: boolean
  data: T
  error?: string
  message?: string
}

export interface PaginatedResponse<T> extends ApiResponse<T[]> {
  total: number
  page: number
  limit: number
}

export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface TaskRecord {
  task_id: string
  project_id: string
  workflow: string
  status: TaskStatus
  progress: number
  current_step?: string
  error?: string
  result?: Record<string, unknown>
  created_at: string
  updated_at: string
}

export type IssueSeverity = 'fatal' | 'high' | 'medium' | 'low'
export type IssueCategory = 'completeness' | 'consistency' | 'compliance' | 'evidence' | 'format' | 'fatal_risk'

export interface ReviewIssue {
  issue_id: string
  severity: IssueSeverity
  category: IssueCategory
  location: string
  description: string
  evidence?: string
  suggestion: string
  auto_fixable: boolean
}

export interface ReviewReport {
  report_id: string
  bid_file: string
  created_at: string
  issues: ReviewIssue[]
  summary: Record<IssueSeverity, number>
  fatal_count: number
  pass_rate: number
}

export interface SlideSpec {
  slide_index: number
  layout_name: string
  title: string
  body_points: string[]
  has_table: boolean
  table_data?: string[][]
  speaker_notes: string
  source_section_id: string
}

export interface FileRecord {
  filename: string
  file_type: string
  size: number
  created_at: string
}

export type FileType =
  | 'template_docx'
  | 'ppt_template'
  | 'outline'
  | 'project_info'
  | 'review_rules'
  | 'bid_doc'
  | 'knowledge'

export interface WsMessage {
  type: 'progress' | 'log' | 'step_complete' | 'error' | 'done'
  task_id: string
  progress?: number
  message: string
  timestamp: string
}
```

- [ ] **Step 2: Create `frontend/src/api/client.ts`**

```typescript
import axios from 'axios'

const client = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

export default client
```

- [ ] **Step 3: Create `frontend/src/api/projects.ts`**

```typescript
import client from './client'
import type { ApiResponse, ProjectProfile } from '../types'

export interface CreateProjectPayload {
  project_name: string
  bidder_name: string
  tender_org: string
  project_type: string
  budget?: number
  deadline?: string
}

export async function createProject(payload: CreateProjectPayload): Promise<ProjectProfile> {
  const res = await client.post<ApiResponse<ProjectProfile>>('/projects', payload)
  return res.data.data
}

export async function listProjects(): Promise<ProjectProfile[]> {
  const res = await client.get<ApiResponse<ProjectProfile[]>>('/projects')
  return res.data.data
}

export async function getProject(projectId: string): Promise<ProjectProfile> {
  const res = await client.get<ApiResponse<ProjectProfile>>(`/projects/${projectId}`)
  return res.data.data
}
```

- [ ] **Step 4: Create `frontend/src/api/tasks.ts`**

```typescript
import client from './client'
import type { ApiResponse, TaskRecord } from '../types'

export async function triggerGenerate(projectId: string, templateFile = 'template.docx', outlineFile = 'outline.json'): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(`/tasks/generate/${projectId}`, {
    template_file: templateFile,
    outline_file: outlineFile,
  })
  return res.data.data.task_id
}

export async function triggerReview(projectId: string, bidFile = 'bid_document.docx', rulesFile = 'review_rules.md'): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(`/tasks/review/${projectId}`, {
    bid_file: bidFile,
    review_rules_file: rulesFile,
  })
  return res.data.data.task_id
}

export async function triggerPpt(projectId: string, bidFile = 'bid_document.docx', pptTemplate = 'ppt_template.pptx', pageLimit = 20): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(`/tasks/ppt/${projectId}`, {
    bid_file: bidFile,
    ppt_template_file: pptTemplate,
    page_limit: pageLimit,
  })
  return res.data.data.task_id
}

export async function getTask(taskId: string): Promise<TaskRecord> {
  const res = await client.get<ApiResponse<TaskRecord>>(`/tasks/${taskId}`)
  return res.data.data
}

export async function listTasks(projectId: string): Promise<TaskRecord[]> {
  const res = await client.get<ApiResponse<TaskRecord[]>>(`/tasks/project/${projectId}`)
  return res.data.data
}

export async function cancelTask(taskId: string): Promise<void> {
  await client.post(`/tasks/${taskId}/cancel`)
}
```

- [ ] **Step 5: Create `frontend/src/api/files.ts`**

```typescript
import client from './client'
import type { ApiResponse, FileRecord, FileType } from '../types'

export async function uploadFile(projectId: string, file: File, fileType: FileType): Promise<FileRecord> {
  const form = new FormData()
  form.append('file', file)
  form.append('file_type', fileType)
  const res = await client.post<ApiResponse<FileRecord>>(
    `/files/upload/${projectId}`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  )
  return res.data.data
}

export async function listFiles(projectId: string): Promise<Record<string, FileRecord[]>> {
  const res = await client.get<ApiResponse<Record<string, FileRecord[]>>>(`/files/list/${projectId}`)
  return res.data.data
}

export function downloadUrl(projectId: string, filename: string): string {
  return `/api/v1/files/download/${projectId}/${filename}`
}
```

- [ ] **Step 6: Create `frontend/src/api/rag.ts`**

```typescript
import client from './client'
import type { ApiResponse } from '../types'

export async function ingestRag(projectId: string): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(`/rag/ingest/${projectId}`)
  return res.data.data.task_id
}

export async function getRagStatus(projectId: string): Promise<string> {
  const res = await client.get<ApiResponse<{ status: string }>>(`/rag/status/${projectId}`)
  return res.data.data.status
}
```

- [ ] **Step 7: Commit API layer**

```bash
git add frontend/src/
git commit -m "feat: TypeScript types + Axios API client layer"
```

---

### Task 8: Store + Hooks

**Files:**
- Create: `frontend/src/store/projectStore.ts`
- Create: `frontend/src/hooks/useProject.ts`
- Create: `frontend/src/hooks/useTaskProgress.ts`

- [ ] **Step 1: Create `frontend/src/store/projectStore.ts`**

```typescript
import { create } from 'zustand'
import type { ProjectProfile } from '../types'

interface ProjectStore {
  currentProject: ProjectProfile | null
  projects: ProjectProfile[]
  setCurrentProject: (project: ProjectProfile | null) => void
  setProjects: (projects: ProjectProfile[]) => void
}

export const useProjectStore = create<ProjectStore>((set) => ({
  currentProject: null,
  projects: [],
  setCurrentProject: (project) => set({ currentProject: project }),
  setProjects: (projects) => set({ projects }),
}))
```

- [ ] **Step 2: Create `frontend/src/hooks/useProject.ts`**

```typescript
import { useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { useProjectStore } from '../store/projectStore'
import { getProject } from '../api/projects'

export function useProject() {
  const { projectId } = useParams<{ projectId: string }>()
  const { currentProject, setCurrentProject } = useProjectStore()

  useEffect(() => {
    if (projectId && currentProject?.project_id !== projectId) {
      getProject(projectId).then(setCurrentProject).catch(console.error)
    }
  }, [projectId, currentProject?.project_id, setCurrentProject])

  return { project: currentProject, projectId }
}
```

- [ ] **Step 3: Create `frontend/src/hooks/useTaskProgress.ts`**

```typescript
import { useEffect, useRef, useState } from 'react'
import type { TaskStatus, WsMessage } from '../types'

export interface TaskProgress {
  taskId: string | null
  status: TaskStatus
  progress: number
  message: string
  logs: string[]
}

const WS_BASE = window.location.protocol === 'https:'
  ? `wss://${window.location.host}`
  : `ws://${window.location.host}`

export function useTaskProgress(taskId: string | null) {
  const [state, setState] = useState<TaskProgress>({
    taskId,
    status: 'pending',
    progress: 0,
    message: '',
    logs: [],
  })
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (!taskId) return

    // Reset state for new task
    setState({ taskId, status: 'pending', progress: 0, message: '', logs: [] })

    const ws = new WebSocket(`${WS_BASE}/api/v1/ws/tasks/${taskId}`)
    wsRef.current = ws

    ws.onmessage = (event) => {
      try {
        const msg: WsMessage = JSON.parse(event.data)
        setState((prev) => ({
          ...prev,
          status: (msg.type === 'error' ? 'failed' : msg.type === 'done' ? 'completed' : prev.status) as TaskStatus,
          progress: msg.progress ?? prev.progress,
          message: msg.message,
          logs: msg.type === 'log' ? [...prev.logs, msg.message] : prev.logs,
        }))
      } catch {
        // ignore malformed messages
      }
    }

    ws.onerror = () => {
      setState((prev) => ({ ...prev, status: 'failed', message: 'WebSocket 连接错误' }))
    }

    return () => {
      ws.close()
      wsRef.current = null
    }
  }, [taskId])

  return state
}
```

- [ ] **Step 4: Create test setup file `frontend/src/test-setup.ts`**

```typescript
import '@testing-library/jest-dom'
```

- [ ] **Step 5: Commit store + hooks**

```bash
git add frontend/src/store/ frontend/src/hooks/ frontend/src/test-setup.ts
git commit -m "feat: Zustand store + useProject + useTaskProgress hooks"
```

---

### Task 9: Shared Components

**Files:**
- Create: `frontend/src/components/Layout.tsx`
- Create: `frontend/src/components/StatusBadge.tsx`
- Create: `frontend/src/components/FileUploader.tsx`
- Create: `frontend/src/components/ProgressPanel.tsx`
- Create: `frontend/src/components/ReviewIssueTable.tsx`

- [ ] **Step 1: Create `frontend/src/components/StatusBadge.tsx`**

```typescript
import { Tag } from 'antd'
import type { TaskStatus } from '../types'

const STATUS_COLOR: Record<TaskStatus, string> = {
  pending: 'default',
  running: 'processing',
  completed: 'success',
  failed: 'error',
  cancelled: 'warning',
}

const STATUS_LABEL: Record<TaskStatus, string> = {
  pending: '等待中',
  running: '运行中',
  completed: '已完成',
  failed: '失败',
  cancelled: '已取消',
}

export function StatusBadge({ status }: { status: TaskStatus }) {
  return <Tag color={STATUS_COLOR[status]}>{STATUS_LABEL[status]}</Tag>
}
```

- [ ] **Step 2: Create `frontend/src/components/FileUploader.tsx`**

```typescript
import { Upload, Button, message } from 'antd'
import { UploadOutlined } from '@ant-design/icons'
import type { UploadProps } from 'antd'
import { uploadFile } from '../api/files'
import type { FileType } from '../types'

interface FileUploaderProps {
  projectId: string
  fileType: FileType
  label: string
  accept?: string
  onSuccess?: (filename: string) => void
}

export function FileUploader({ projectId, fileType, label, accept, onSuccess }: FileUploaderProps) {
  const props: UploadProps = {
    accept,
    showUploadList: false,
    customRequest: async ({ file, onSuccess: done, onError }) => {
      try {
        const record = await uploadFile(projectId, file as File, fileType)
        message.success(`${label} 上传成功`)
        done?.(record)
        onSuccess?.(record.filename)
      } catch (err) {
        message.error(`${label} 上传失败`)
        onError?.(err as Error)
      }
    },
  }

  return (
    <Upload {...props}>
      <Button icon={<UploadOutlined />}>{label}</Button>
    </Upload>
  )
}
```

- [ ] **Step 3: Create `frontend/src/components/ProgressPanel.tsx`**

```typescript
import { Progress, List, Typography, Space } from 'antd'
import type { TaskProgress } from '../hooks/useTaskProgress'
import { StatusBadge } from './StatusBadge'

const { Text } = Typography

interface ProgressPanelProps {
  progress: TaskProgress
}

export function ProgressPanel({ progress }: ProgressPanelProps) {
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Space>
        <StatusBadge status={progress.status} />
        <Text>{progress.message}</Text>
      </Space>
      <Progress percent={progress.progress} status={progress.status === 'failed' ? 'exception' : undefined} />
      {progress.logs.length > 0 && (
        <List
          size="small"
          header={<Text strong>运行日志</Text>}
          dataSource={progress.logs}
          renderItem={(log) => <List.Item><Text type="secondary">{log}</Text></List.Item>}
          style={{ maxHeight: 200, overflowY: 'auto' }}
        />
      )}
    </Space>
  )
}
```

- [ ] **Step 4: Create `frontend/src/components/ReviewIssueTable.tsx`**

```typescript
import { Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { ReviewIssue, IssueSeverity } from '../types'

const SEVERITY_COLOR: Record<IssueSeverity, string> = {
  fatal: 'red',
  high: 'orange',
  medium: 'gold',
  low: 'blue',
}

const { Text } = Typography

const columns: ColumnsType<ReviewIssue> = [
  {
    title: '严重度',
    dataIndex: 'severity',
    key: 'severity',
    width: 90,
    filters: [
      { text: 'FATAL', value: 'fatal' },
      { text: 'HIGH', value: 'high' },
      { text: 'MEDIUM', value: 'medium' },
      { text: 'LOW', value: 'low' },
    ],
    onFilter: (value, record) => record.severity === value,
    render: (sev: IssueSeverity) => <Tag color={SEVERITY_COLOR[sev]}>{sev.toUpperCase()}</Tag>,
  },
  { title: '位置', dataIndex: 'location', key: 'location', width: 200 },
  { title: '描述', dataIndex: 'description', key: 'description' },
  { title: '建议', dataIndex: 'suggestion', key: 'suggestion' },
  {
    title: '可自动修复',
    dataIndex: 'auto_fixable',
    key: 'auto_fixable',
    width: 110,
    render: (v: boolean) => <Text type={v ? 'success' : 'secondary'}>{v ? '是' : '否'}</Text>,
  },
]

export function ReviewIssueTable({ issues }: { issues: ReviewIssue[] }) {
  return (
    <Table
      columns={columns}
      dataSource={issues}
      rowKey="issue_id"
      size="small"
      pagination={{ pageSize: 20 }}
    />
  )
}
```

- [ ] **Step 5: Create `frontend/src/components/Layout.tsx`**

```typescript
import { Layout as AntLayout, Menu, Typography } from 'antd'
import { Outlet, useNavigate, useParams } from 'react-router-dom'
import {
  FolderAddOutlined,
  UploadOutlined,
  PlayCircleOutlined,
  DownloadOutlined,
  FileSearchOutlined,
} from '@ant-design/icons'

const { Sider, Content, Header } = AntLayout
const { Title } = Typography

export function Layout() {
  const navigate = useNavigate()
  const { projectId } = useParams<{ projectId?: string }>()

  const menuItems = projectId
    ? [
        { key: 'files', icon: <UploadOutlined />, label: '上传文件', onClick: () => navigate(`/projects/${projectId}/files`) },
        { key: 'execute', icon: <PlayCircleOutlined />, label: '执行任务', onClick: () => navigate(`/projects/${projectId}/execute`) },
        { key: 'results', icon: <DownloadOutlined />, label: '下载结果', onClick: () => navigate(`/projects/${projectId}/results`) },
        { key: 'review', icon: <FileSearchOutlined />, label: '校核报告', onClick: () => navigate(`/projects/${projectId}/review`) },
      ]
    : []

  return (
    <AntLayout style={{ minHeight: '100vh' }}>
      <Header style={{ display: 'flex', alignItems: 'center', background: '#001529' }}>
        <Title level={4} style={{ color: '#fff', margin: 0 }}>辅助竞标 Agent</Title>
      </Header>
      <AntLayout>
        <Sider width={200}>
          <Menu
            theme="dark"
            mode="inline"
            items={[
              { key: 'create', icon: <FolderAddOutlined />, label: '新建项目', onClick: () => navigate('/projects/create') },
              ...menuItems,
            ]}
          />
        </Sider>
        <Content style={{ padding: 24 }}>
          <Outlet />
        </Content>
      </AntLayout>
    </AntLayout>
  )
}
```

- [ ] **Step 6: Commit components**

```bash
git add frontend/src/components/
git commit -m "feat: shared UI components (Layout, StatusBadge, FileUploader, ProgressPanel, ReviewIssueTable)"
```

---

### Task 10: Pages + App Routing

**Files:**
- Create: `frontend/src/pages/ProjectCreate.tsx`
- Create: `frontend/src/pages/FileUpload.tsx`
- Create: `frontend/src/pages/TaskExecute.tsx`
- Create: `frontend/src/pages/ResultDownload.tsx`
- Create: `frontend/src/pages/ReviewReport.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/main.tsx`

- [ ] **Step 1: Create `frontend/src/pages/ProjectCreate.tsx`**

```typescript
import { Form, Input, InputNumber, DatePicker, Button, Card, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import { createProject } from '../api/projects'
import { useProjectStore } from '../store/projectStore'

export function ProjectCreate() {
  const [form] = Form.useForm()
  const navigate = useNavigate()
  const setCurrentProject = useProjectStore((s) => s.setCurrentProject)

  const onFinish = async (values: {
    project_name: string
    bidder_name: string
    tender_org: string
    project_type: string
    budget?: number
    deadline?: { format: (fmt: string) => string }
  }) => {
    try {
      const project = await createProject({
        ...values,
        deadline: values.deadline?.format('YYYY-MM-DD'),
      })
      setCurrentProject(project)
      message.success('项目创建成功')
      navigate(`/projects/${project.project_id}/files`)
    } catch {
      message.error('创建失败，请重试')
    }
  }

  return (
    <Card title="新建竞标项目" style={{ maxWidth: 600 }}>
      <Form form={form} layout="vertical" onFinish={onFinish}>
        <Form.Item name="project_name" label="项目名称" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item name="bidder_name" label="投标单位" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item name="tender_org" label="招标单位" rules={[{ required: true }]}>
          <Input />
        </Form.Item>
        <Form.Item name="project_type" label="项目类型" rules={[{ required: true }]}>
          <Input placeholder="服务类 / 工程类 / 货物类" />
        </Form.Item>
        <Form.Item name="budget" label="预算（万元）">
          <InputNumber style={{ width: '100%' }} />
        </Form.Item>
        <Form.Item name="deadline" label="截止日期">
          <DatePicker style={{ width: '100%' }} />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit" block>
            创建项目
          </Button>
        </Form.Item>
      </Form>
    </Card>
  )
}
```

- [ ] **Step 2: Create `frontend/src/pages/FileUpload.tsx`**

```typescript
import { Card, Space, Divider, Typography } from 'antd'
import { FileUploader } from '../components/FileUploader'
import { useProject } from '../hooks/useProject'

const { Title } = Typography

export function FileUpload() {
  const { projectId } = useProject()
  if (!projectId) return null

  return (
    <Card title="上传项目文件">
      <Space direction="vertical" style={{ width: '100%' }}>
        <Title level={5}>Workflow A — 生成竞标文档</Title>
        <FileUploader projectId={projectId} fileType="template_docx" label="上传 Word 模板 (.docx)" accept=".docx" />
        <FileUploader projectId={projectId} fileType="outline" label="上传大纲 (.json)" accept=".json" />
        <Divider />
        <Title level={5}>Workflow B — 校核竞标文档</Title>
        <FileUploader projectId={projectId} fileType="bid_doc" label="上传竞标文件 (.docx)" accept=".docx" />
        <FileUploader projectId={projectId} fileType="review_rules" label="上传校核规则 (.md)" accept=".md,.txt" />
        <Divider />
        <Title level={5}>Workflow C — 生成 PPT</Title>
        <FileUploader projectId={projectId} fileType="ppt_template" label="上传 PPT 模板 (.pptx)" accept=".pptx" />
        <Divider />
        <Title level={5}>知识库文档（可多次上传）</Title>
        <FileUploader projectId={projectId} fileType="knowledge" label="上传知识库文档" accept=".pdf,.docx,.txt,.md" />
      </Space>
    </Card>
  )
}
```

- [ ] **Step 3: Create `frontend/src/pages/TaskExecute.tsx`**

```typescript
import { Card, Button, Space, Divider, Typography, InputNumber } from 'antd'
import { useState } from 'react'
import { useProject } from '../hooks/useProject'
import { useTaskProgress } from '../hooks/useTaskProgress'
import { triggerGenerate, triggerReview, triggerPpt, cancelTask } from '../api/tasks'
import { ingestRag } from '../api/rag'
import { ProgressPanel } from '../components/ProgressPanel'

const { Title } = Typography

export function TaskExecute() {
  const { projectId } = useProject()
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null)
  const [pageLimit, setPageLimit] = useState<number>(20)
  const progress = useTaskProgress(activeTaskId)

  if (!projectId) return null

  const run = (trigger: () => Promise<string>) => async () => {
    try {
      const taskId = await trigger()
      setActiveTaskId(taskId)
    } catch {
      // message already shown by API layer
    }
  }

  return (
    <Card title="执行工作流任务">
      <Space direction="vertical" style={{ width: '100%' }}>
        <Title level={5}>知识库</Title>
        <Button onClick={run(() => ingestRag(projectId))}>构建知识库索引</Button>

        <Divider />
        <Title level={5}>Workflow A — 生成竞标文档</Title>
        <Button type="primary" onClick={run(() => triggerGenerate(projectId))}>
          开始生成
        </Button>

        <Divider />
        <Title level={5}>Workflow B — 校核竞标文档</Title>
        <Button onClick={run(() => triggerReview(projectId))}>开始校核</Button>

        <Divider />
        <Title level={5}>Workflow C — 生成 PPT</Title>
        <Space>
          <span>最大页数：</span>
          <InputNumber min={5} max={50} value={pageLimit} onChange={(v) => setPageLimit(v ?? 20)} />
          <Button onClick={run(() => triggerPpt(projectId, 'bid_document.docx', 'ppt_template.pptx', pageLimit))}>
            生成 PPT
          </Button>
        </Space>

        {activeTaskId && (
          <>
            <Divider />
            <ProgressPanel progress={progress} />
            <Button danger onClick={() => cancelTask(activeTaskId)}>
              取消任务
            </Button>
          </>
        )}
      </Space>
    </Card>
  )
}
```

- [ ] **Step 4: Create `frontend/src/pages/ResultDownload.tsx`**

```typescript
import { Card, List, Button, Typography, Space } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { useEffect, useState } from 'react'
import { useProject } from '../hooks/useProject'
import { listFiles, downloadUrl } from '../api/files'
import type { FileRecord } from '../types'

const { Text } = Typography

const OUTPUT_TYPES = ['outputs']

export function ResultDownload() {
  const { projectId } = useProject()
  const [files, setFiles] = useState<FileRecord[]>([])

  useEffect(() => {
    if (!projectId) return
    listFiles(projectId).then((grouped) => {
      const outputs: FileRecord[] = []
      for (const type of OUTPUT_TYPES) {
        outputs.push(...(grouped[type] ?? []))
      }
      setFiles(outputs)
    })
  }, [projectId])

  if (!projectId) return null

  return (
    <Card title="下载输出文件">
      {files.length === 0 ? (
        <Text type="secondary">暂无输出文件，请先执行任务。</Text>
      ) : (
        <List
          dataSource={files}
          renderItem={(file) => (
            <List.Item
              actions={[
                <Button
                  key="dl"
                  icon={<DownloadOutlined />}
                  href={downloadUrl(projectId, file.filename)}
                  download
                >
                  下载
                </Button>,
              ]}
            >
              <Space>
                <Text strong>{file.filename}</Text>
                <Text type="secondary">({(file.size / 1024).toFixed(1)} KB)</Text>
              </Space>
            </List.Item>
          )}
        />
      )}
    </Card>
  )
}
```

- [ ] **Step 5: Create `frontend/src/pages/ReviewReport.tsx`**

```typescript
import { Card, Statistic, Row, Col, Typography, Spin, Alert } from 'antd'
import { useEffect, useState } from 'react'
import { useProject } from '../hooks/useProject'
import { downloadUrl } from '../api/files'
import { ReviewIssueTable } from '../components/ReviewIssueTable'
import type { ReviewReport as ReviewReportType } from '../types'
import client from '../api/client'

const { Title, Text } = Typography

export function ReviewReport() {
  const { projectId } = useProject()
  const [report, setReport] = useState<ReviewReportType | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!projectId) return
    setLoading(true)
    const url = downloadUrl(projectId, 'review_report.json')
    client
      .get<ReviewReportType>(url, { baseURL: '' })
      .then((res) => setReport(res.data))
      .catch(() => setError('未找到校核报告，请先执行 Workflow B。'))
      .finally(() => setLoading(false))
  }, [projectId])

  if (!projectId) return null
  if (loading) return <Spin />
  if (error) return <Alert type="warning" message={error} />
  if (!report) return null

  return (
    <Card title="竞标文件校核报告">
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Statistic title="通过率" value={report.pass_rate} suffix="%" valueStyle={{ color: report.pass_rate >= 80 ? '#3f8600' : '#cf1322' }} />
        </Col>
        <Col span={6}>
          <Statistic title="废标风险" value={report.fatal_count} valueStyle={{ color: report.fatal_count > 0 ? '#cf1322' : '#3f8600' }} />
        </Col>
        <Col span={6}>
          <Statistic title="总问题数" value={report.issues.length} />
        </Col>
      </Row>
      <Title level={5}>问题列表</Title>
      <Text type="secondary" style={{ display: 'block', marginBottom: 12 }}>
        校核文件：{report.bid_file} | 生成时间：{report.created_at}
      </Text>
      <ReviewIssueTable issues={report.issues} />
    </Card>
  )
}
```

- [ ] **Step 6: Create `frontend/src/App.tsx`**

```typescript
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ProjectCreate } from './pages/ProjectCreate'
import { FileUpload } from './pages/FileUpload'
import { TaskExecute } from './pages/TaskExecute'
import { ResultDownload } from './pages/ResultDownload'
import { ReviewReport } from './pages/ReviewReport'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/projects/create" replace />} />
          <Route path="projects/create" element={<ProjectCreate />} />
          <Route path="projects/:projectId/files" element={<FileUpload />} />
          <Route path="projects/:projectId/execute" element={<TaskExecute />} />
          <Route path="projects/:projectId/results" element={<ResultDownload />} />
          <Route path="projects/:projectId/review" element={<ReviewReport />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
```

- [ ] **Step 7: Create `frontend/src/main.tsx`**

```typescript
import React from 'react'
import ReactDOM from 'react-dom/client'
import { App } from './App'
import 'antd/dist/reset.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
```

- [ ] **Step 8: Commit pages + App**

```bash
git add frontend/src/pages/ frontend/src/App.tsx frontend/src/main.tsx
git commit -m "feat: 5 pages (ProjectCreate, FileUpload, TaskExecute, ResultDownload, ReviewReport) + App routing"
```

---

### Task 11: Frontend Verification

- [ ] **Step 1: Run TypeScript type check**

```bash
cd frontend && npx tsc --noEmit
```
Expected: No type errors

- [ ] **Step 2: Run production build**

```bash
cd frontend && npm run build
```
Expected: `dist/` directory created, no build errors

- [ ] **Step 3: Manual smoke test checklist**

Start backend: `cd D:\project\writing_agent && uvicorn backend.main:app --reload`
Start frontend dev server: `cd frontend && npm run dev`
Open browser at `http://localhost:5173`

- [ ] New project form renders at `/projects/create`
- [ ] Filling and submitting form navigates to file upload page
- [ ] File upload buttons appear for all file types
- [ ] Task execute page shows workflow trigger buttons
- [ ] Results download page shows empty state when no outputs
- [ ] Review report page shows warning when no report found
- [ ] Sidebar navigation works between pages

- [ ] **Step 4: Commit verification**

```bash
git add frontend/
git commit -m "feat: frontend build verified (5 pages, React 18 + Ant Design 5)"
git tag v0.3.0-phase3
```

---

## Summary

Phase 3 adds Workflow C and the React frontend:

| Component | Files | Description |
|-----------|-------|-------------|
| State model update | `backend/models/workflow.py` | `bid_text` + `available_layouts` fields in `BidToPptState` |
| PPT prompt | `config/prompts/ppt/outline_extract.md` | Jinja2 prompt for outline extraction |
| Workflow C | `backend/workflows/bid_to_ppt.py` | 5-node LangGraph: load → extract → map → render → write |
| API endpoint | `backend/api/v1/tasks.py` | `POST /tasks/ppt/{id}` + `_run_ppt` background function |
| Backend tests | 3 integration + 2 unit + 2 API tests | TDD coverage for all new backend code |
| Frontend scaffold | `frontend/package.json`, `vite.config.ts`, `tsconfig.json` | Vite 6 + React 18 + TypeScript |
| API client | `frontend/src/api/` (5 files) | Typed Axios calls for all API endpoints |
| Types | `frontend/src/types/index.ts` | TypeScript interfaces mirroring backend models |
| Store + Hooks | `projectStore.ts`, `useProject.ts`, `useTaskProgress.ts` | Zustand state + WebSocket progress hook |
| Components | 5 shared components | Layout, StatusBadge, FileUploader, ProgressPanel, ReviewIssueTable |
| Pages | 5 pages + App.tsx + main.tsx | Full user flow: create → upload → execute → download → review |
