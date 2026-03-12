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
    match = re.search(r"\[.*\]", response, re.DOTALL)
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
