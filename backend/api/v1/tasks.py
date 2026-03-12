"""任务管理 API。"""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_settings
from backend.db import crud
from backend.models.project import OutlineItem, ProjectProfile

router = APIRouter(prefix="/tasks", tags=["tasks"])

# task_id -> asyncio.Task 映射（用于取消）
_running_tasks: dict[str, asyncio.Task] = {}


class GenerateRequest(BaseModel):
    template_file: str = "template.docx"
    outline_file: str = "outline.json"
    options: dict[str, Any] = {}


class ReviewRequest(BaseModel):
    bid_file: str = "bid_document.docx"
    review_rules_file: str = "review_rules.md"
    options: dict[str, Any] = {}


class PptRequest(BaseModel):
    bid_file: str = "bid_document.docx"
    ppt_template_file: str = "ppt_template.pptx"
    page_limit: int = 20


class RewriteRequest(BaseModel):
    section_id: str
    issue_ids: list[str] = []
    bid_file: str = "bid_document.docx"


async def _run_generate(task_id: str, project_id: str, req: GenerateRequest, settings):
    import json
    from backend.db.database import SessionLocal
    from backend.tools.llm_client import build_embedder, build_llm_client
    from backend.workflows.generate_bid_doc import run_generate_workflow

    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        profile = ProjectProfile(**record.data)
        workspace = settings.workspace_for(project_id)
        outline_path = workspace / "inputs" / req.outline_file
        outline_raw = json.loads(outline_path.read_text(encoding="utf-8"))
        items = outline_raw if isinstance(outline_raw, list) else outline_raw.get("items", [])
        outline = [OutlineItem(**i) for i in items]

        crud.update_task_status(db, task_id, status="running", progress=5, current_step="初始化")
    finally:
        db.close()

    llm = build_llm_client(settings)
    embedder = build_embedder(settings)

    db = SessionLocal()
    try:
        try:
            result = await run_generate_workflow(
                task_id=task_id,
                project_profile=profile,
                outline=outline,
                template_path=workspace / "inputs" / req.template_file,
                knowledge_dir=workspace / "inputs" / "knowledge",
                workspace=workspace,
                llm_client=llm,
                embedder=embedder,
            )
            crud.update_task_status(
                db, task_id, status=result["status"],
                progress=result.get("progress", 100),
                result={"output_docx": result.get("output_docx_path")},
            )
        except asyncio.CancelledError:
            crud.update_task_status(db, task_id, status="cancelled", progress=0)
        except Exception as e:
            crud.update_task_status(db, task_id, status="failed", error=str(e))
    finally:
        db.close()


async def _run_review(task_id: str, project_id: str, req: ReviewRequest, settings):
    # asyncio already imported at module top
    from backend.db.database import SessionLocal
    from backend.tools.llm_client import build_embedder, build_llm_client
    from backend.workflows.review_bid_doc import run_review_workflow

    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        if record is None:
            crud.update_task_status(db, task_id, status="failed", error="项目不存在")
            return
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
        if record is None:
            crud.update_task_status(db, task_id, status="failed", error="项目不存在")
            return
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


@router.post("/generate/{project_id}")
async def trigger_generate(
    project_id: str,
    req: GenerateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    task_id = str(uuid.uuid4())
    crud.create_task(db, task_id=task_id, project_id=project_id, workflow="generate_bid_doc")
    background_tasks.add_task(_run_generate, task_id, project_id, req, settings)
    return {"success": True, "data": {"task_id": task_id}, "message": "任务已启动"}


# C3: /project/{project_id} route placed BEFORE /{task_id} to avoid shadowing
@router.get("/project/{project_id}")
def list_tasks(project_id: str, db: Session = Depends(get_db)):
    tasks = crud.list_tasks_by_project(db, project_id)
    return {
        "success": True,
        "data": [
            {
                "task_id": t.task_id,
                "workflow": t.workflow,
                "status": t.status,
                "progress": t.progress,
                "created_at": t.created_at.isoformat(),
            }
            for t in tasks
        ],
    }


@router.get("/{task_id}")
def get_task(task_id: str, db: Session = Depends(get_db)):
    record = crud.get_task(db, task_id)
    if not record:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {
        "success": True,
        "data": {
            "task_id": record.task_id,
            "project_id": record.project_id,
            "workflow": record.workflow,
            "status": record.status,
            "progress": record.progress,
            "current_step": record.current_step,
            "error": record.error,
            "result": record.result,
            "created_at": record.created_at.isoformat(),
            "updated_at": record.updated_at.isoformat(),
        },
    }


@router.get("/{task_id}/logs")
def get_task_logs(task_id: str, db: Session = Depends(get_db)):
    record = crud.get_task(db, task_id)
    if not record:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "data": {"logs": record.logs or []}}


@router.post("/{task_id}/cancel")
def cancel_task(task_id: str, db: Session = Depends(get_db)):
    ok = crud.request_task_cancel(db, task_id)
    if not ok:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "取消请求已发送"}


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
