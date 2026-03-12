"""文件上传与下载 API。"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_settings
from backend.db import crud

router = APIRouter(prefix="/files", tags=["files"])

_FILE_TYPE_PATHS = {
    "template_docx": "inputs/template.docx",
    "ppt_template": "inputs/ppt_template.pptx",
    "outline": "inputs/outline.json",
    "project_info": "inputs/project_info.json",
    "review_rules": "inputs/review_rules.md",
    "bid_doc": "inputs/bid_document.docx",
    "knowledge": None,  # 动态：inputs/knowledge/{filename}
}

_VALID_FILE_TYPES = set(_FILE_TYPE_PATHS.keys())


@router.post("/upload/{project_id}")
async def upload_file(
    project_id: str,
    file: UploadFile = File(...),
    file_type: str = Form(...),
    settings=Depends(get_settings),
    db: Session = Depends(get_db),
):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    if file_type not in _VALID_FILE_TYPES:
        raise HTTPException(status_code=400, detail=f"无效 file_type，有效值: {sorted(_VALID_FILE_TYPES)}")

    workspace = settings.workspace_for(project_id)
    if file_type == "knowledge":
        dest = workspace / "inputs" / "knowledge" / file.filename
    else:
        dest = workspace / _FILE_TYPE_PATHS[file_type]

    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    return {"success": True, "data": {"path": str(dest), "file_type": file_type}, "message": "上传成功"}


@router.get("/list/{project_id}")
def list_files(project_id: str, settings=Depends(get_settings), db: Session = Depends(get_db)):
    if crud.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    workspace = settings.workspace_for(project_id)
    result = {}
    for file_type, rel_path in _FILE_TYPE_PATHS.items():
        if rel_path is None:
            k_dir = workspace / "inputs" / "knowledge"
            result[file_type] = [f.name for f in k_dir.iterdir() if f.is_file()] if k_dir.exists() else []
        else:
            p = workspace / rel_path
            result[file_type] = p.name if p.exists() else None
    return {"success": True, "data": result}


@router.get("/download/{project_id}/{filename}")
def download_file(project_id: str, filename: str, settings=Depends(get_settings)):
    workspace = settings.workspace_for(project_id)
    file_path = workspace / "outputs" / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path=str(file_path), filename=filename)
