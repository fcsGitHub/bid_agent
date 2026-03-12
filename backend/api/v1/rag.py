"""知识库管理 API。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_settings
from backend.db import crud

router = APIRouter(prefix="/rag", tags=["rag"])

_rag_build_status: dict[str, str] = {}  # project_id -> status


async def _build_rag_task(project_id: str, knowledge_dir: Path, settings) -> None:
    from backend.tools.llm_client import build_embedder
    from backend.tools.rag_tools import RAGStore, ingest_directory

    _rag_build_status[project_id] = "building"
    try:
        workspace = settings.workspace_for(project_id)
        embedder = build_embedder(settings)
        store = RAGStore(index_dir=workspace / "vector_store", embedder=embedder)
        count = ingest_directory(knowledge_dir, store, settings.rag_chunk_size, settings.rag_chunk_overlap)
        _rag_build_status[project_id] = f"ready:{count}"
    except Exception as e:
        _rag_build_status[project_id] = f"failed:{e}"


@router.post("/ingest/{project_id}")
async def ingest_knowledge(
    project_id: str,
    background_tasks: BackgroundTasks,
    settings=Depends(get_settings),
    db: Session = Depends(get_db),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    knowledge_dir = settings.workspace_for(project_id) / "inputs" / "knowledge"
    if not knowledge_dir.exists() or not list(knowledge_dir.iterdir()):
        raise HTTPException(status_code=400, detail="knowledge 目录为空，请先上传知识库文档")
    _rag_build_status[project_id] = "pending"
    background_tasks.add_task(_build_rag_task, project_id, knowledge_dir, settings)
    return {"success": True, "message": "知识库构建已启动"}


@router.get("/status/{project_id}")
def rag_status(project_id: str):
    status = _rag_build_status.get(project_id, "not_started")
    return {"success": True, "data": {"status": status}}


class QueryRequest(BaseModel):
    query: str
    top_k: int = 4


@router.post("/query/{project_id}")
def query_rag(project_id: str, req: QueryRequest, settings=Depends(get_settings)):
    from backend.tools.llm_client import build_embedder
    from backend.tools.rag_tools import RAGStore

    workspace = settings.workspace_for(project_id)
    embedder = build_embedder(settings)
    store = RAGStore(index_dir=workspace / "vector_store", embedder=embedder)
    if not store.is_built():
        raise HTTPException(status_code=400, detail="知识库尚未构建，请先 POST /rag/ingest/{project_id}")
    store.load()
    results = store.retrieve(req.query, top_k=req.top_k)
    return {"success": True, "data": [r.model_dump() for r in results]}
