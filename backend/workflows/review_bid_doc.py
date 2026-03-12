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
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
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
