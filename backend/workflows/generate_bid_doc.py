"""Workflow A：generate_bid_doc LangGraph StateGraph。

设计原则：
- 运行时依赖（llm、embedder、workspace 等）通过闭包捕获，不进入 state
- 节点间传递 RAGStore 使用显式 store_holder dict，避免猴子补丁
- 节点工厂函数全部为普通 def（返回 async def），在同步上下文中安全构建
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from backend.models.project import OutlineItem, ProjectProfile
from backend.models.workflow import GenerateBidDocState

logger = logging.getLogger(__name__)


def _make_parse_template_node(template_path: Path):
    from backend.tools.template_tools import parse_docx_template

    async def parse_template_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        schema = parse_docx_template(str(template_path))
        logs = list(state.get("logs", []))
        logs.append(f"模板解析完成，发现 {len(schema.sections)} 个章节")
        return {"template_schema": schema, "progress": 10, "logs": logs}

    return parse_template_node


def _make_load_outline_node(outline_path: Path):
    import json
    from backend.models.project import OutlineItem

    async def load_outline_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        raw = json.loads(outline_path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("items", raw)
        outline = [OutlineItem(**item) for item in items]
        logs = list(state.get("logs", []))
        logs.append(f"大纲加载完成，共 {len(outline)} 个顶层章节")
        return {"outline": outline, "progress": 20, "logs": logs}

    return load_outline_node


def _make_build_rag_node(embedder: Any, reranker: Optional[Any],
                         workspace: Path, knowledge_dir: Path,
                         store_holder: dict):
    """store_holder 是一个共享 dict，用于在节点间传递 RAGStore 实例。"""
    from backend.tools.rag_tools import RAGStore, ingest_directory

    async def build_rag_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        store = RAGStore(index_dir=workspace / "vector_store",
                         embedder=embedder, reranker=reranker)
        logs = list(state.get("logs", []))
        if store.is_built():
            store.load()
            logs.append("复用已有知识库索引")
        else:
            count = ingest_directory(knowledge_dir, store)
            logs.append(f"知识库构建完成，共 {count} 个 chunk")
        store_holder["rag_store"] = store  # 显式传递，不污染 state 或 embedder
        return {"progress": 30, "logs": logs}

    return build_rag_node


def _make_generate_sections_node(llm: Any, store_holder: dict, workspace: Path):
    import re
    from jinja2 import Template
    from backend.models.generation import DraftSection

    _UNRESOLVED_RE = re.compile(r"\[待确认[：:][^\]]*\]")
    _PROMPT_PATH = Path("config/prompts/generation/section_draft.md")

    async def generate_sections_node(state: GenerateBidDocState) -> dict:
        outline = state.get("outline") or []
        rag_store = store_holder.get("rag_store")
        profile = state["project_profile"]
        prompt_tmpl = Template(_PROMPT_PATH.read_text(encoding="utf-8"))
        draft_sections: list[DraftSection] = []
        all_unresolved: list[str] = []
        total = len(outline)

        for i, item in enumerate(outline):
            if state.get("cancel_requested"):
                break
            evidence = (rag_store.retrieve(
                query=f"{item.title} {' '.join(item.key_points)}",
                top_k=8, rerank_top_n=4,
            ) if rag_store else [])

            prompt = prompt_tmpl.render(
                section_title=item.title,
                project_name=profile.project_name,
                bidder_name=profile.bidder_name,
                tender_org=profile.tender_org,
                project_type=profile.project_type,
                writing_instruction=item.writing_instruction,
                key_points=item.key_points,
                evidence_chunks=evidence,
                word_limit=item.word_limit or 0,
            )

            try:
                content = await llm.chat(
                    [{"role": "user", "content": prompt}],
                    max_tokens=item.word_limit or 2000,
                )
                unresolved = _UNRESOLVED_RE.findall(content)
                status, error_msg = "draft", None
            except Exception as e:
                logger.error("章节生成失败: %s，错误: %s", item.title, e)
                content, unresolved, status, error_msg = "", [], "failed", str(e)

            draft = DraftSection(
                section_id=item.item_id, title=item.title, content=content,
                evidence_refs=evidence, unresolved_items=unresolved,
                token_usage=len(content), status=status, error_message=error_msg,
            )
            (workspace / "drafts" / f"section_{item.item_id}.json").write_text(
                draft.model_dump_json(indent=2), encoding="utf-8"
            )
            draft_sections.append(draft)
            all_unresolved.extend(unresolved)

        progress = 30 + int(60 * (i + 1) / max(total, 1)) if total else 90
        logs = list(state.get("logs", []))
        logs.append(f"章节生成完成：{len(draft_sections)}/{total}，待确认项 {len(all_unresolved)} 个")
        return {"draft_sections": draft_sections, "unresolved_items": all_unresolved,
                "progress": progress, "logs": logs}

    return generate_sections_node


def _make_assemble_doc_node(workspace: Path, template_path: Optional[Path]):
    from backend.tools.file_output import assemble_docx

    async def assemble_doc_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        output_path = workspace / "outputs" / "bid_document.docx"
        tp = template_path if (template_path and template_path.exists()) else None
        assemble_docx(state["draft_sections"], output_path=output_path, template_path=tp)
        logs = list(state.get("logs", []))
        logs.append(f"文档已生成：{output_path}")
        return {"output_docx_path": str(output_path), "progress": 90, "logs": logs}

    return assemble_doc_node


def _make_write_reports_node(workspace: Path):
    from backend.tools.file_output import write_generation_report, write_unresolved_items

    async def write_reports_node(state: GenerateBidDocState) -> dict:
        write_generation_report(state["draft_sections"],
                                workspace / "outputs" / "generation_report.json")
        write_unresolved_items(state["draft_sections"],
                               workspace / "outputs" / "unresolved_items.json")
        logs = list(state.get("logs", []))
        logs.append("报告已生成")
        return {"generation_report": {"path": str(workspace / "outputs" / "generation_report.json")},
                "status": "completed", "progress": 100, "logs": logs}

    return write_reports_node


def build_workflow_graph(
    template_path: Path,
    outline_path: Path,
    knowledge_dir: Path,
    workspace: Path,
    llm_client: Any,
    embedder: Any,
    reranker: Optional[Any] = None,
) -> Any:
    """构建并编译 LangGraph StateGraph（同步，可重复调用）。"""
    store_holder: dict = {}  # 节点间共享 RAGStore 的显式容器

    graph: StateGraph = StateGraph(GenerateBidDocState)
    graph.add_node("parse_template", _make_parse_template_node(template_path))
    graph.add_node("load_outline", _make_load_outline_node(outline_path))
    graph.add_node("build_rag", _make_build_rag_node(embedder, reranker, workspace, knowledge_dir, store_holder))
    graph.add_node("generate_sections", _make_generate_sections_node(llm_client, store_holder, workspace))
    graph.add_node("assemble_doc", _make_assemble_doc_node(workspace, template_path))
    graph.add_node("write_reports", _make_write_reports_node(workspace))

    graph.set_entry_point("parse_template")
    for src, dst in [
        ("parse_template", "load_outline"),
        ("load_outline", "build_rag"),
        ("build_rag", "generate_sections"),
        ("generate_sections", "assemble_doc"),
        ("assemble_doc", "write_reports"),
        ("write_reports", END),
    ]:
        graph.add_edge(src, dst)

    return graph.compile()


async def run_generate_workflow(
    task_id: str,
    project_profile: ProjectProfile,
    outline: list[OutlineItem],
    template_path: Path,
    knowledge_dir: Path,
    workspace: Path,
    llm_client: Any,
    embedder: Any,
    reranker: Optional[Any] = None,
) -> GenerateBidDocState:
    """运行 Workflow A，返回最终 state。"""
    import json

    # 将 outline 写入 workspace/inputs/outline.json 供 load_outline_node 读取
    outline_path = workspace / "inputs" / "outline.json"
    outline_path.write_text(
        json.dumps([item.model_dump() for item in outline], ensure_ascii=False),
        encoding="utf-8",
    )

    app = build_workflow_graph(
        template_path=template_path,
        outline_path=outline_path,
        knowledge_dir=knowledge_dir,
        workspace=workspace,
        llm_client=llm_client,
        embedder=embedder,
        reranker=reranker,
    )

    initial_state: GenerateBidDocState = {
        "task_id": task_id,
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": False,
        "template_schema": None,
        "outline": outline,
        "draft_sections": [],
        "unresolved_items": [],
        "output_docx_path": None,
        "generation_report": None,
    }

    try:
        return await app.ainvoke(initial_state)
    except Exception as e:
        logger.error("Workflow A 失败: %s", e, exc_info=True)
        return {**initial_state, "status": "failed", "error": str(e)}
