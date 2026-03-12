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
