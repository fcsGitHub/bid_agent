"""项目管理 API 路由。"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.deps import get_db
from backend.db import crud
from backend.models.project import ProjectProfile

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreateRequest(BaseModel):
    project_name: str
    bidder_name: str
    tender_org: str
    project_type: str
    budget: Optional[float] = None
    special_requirements: list[str] = []
    metadata: dict[str, Any] = {}


class ApiResponse(BaseModel):
    success: bool
    data: Any = None
    error: Optional[str] = None
    message: str = "ok"


@router.post("", response_model=ApiResponse)
def create_project(req: ProjectCreateRequest, db: Session = Depends(get_db)):
    project_id = str(uuid.uuid4())
    profile = ProjectProfile(
        project_id=project_id,
        project_name=req.project_name,
        bidder_name=req.bidder_name,
        tender_org=req.tender_org,
        project_type=req.project_type,
        budget=req.budget,
        special_requirements=req.special_requirements,
        metadata=req.metadata,
    )
    crud.create_project(db, project_id=project_id, name=req.project_name, data=profile.model_dump(mode="json"))
    return ApiResponse(success=True, data=profile.model_dump(mode="json"))


@router.get("", response_model=ApiResponse)
def list_projects(db: Session = Depends(get_db)):
    records = crud.list_projects(db)
    return ApiResponse(success=True, data=[r.data for r in records])


@router.get("/{project_id}", response_model=ApiResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    record = crud.get_project(db, project_id)
    if not record:
        raise HTTPException(status_code=404, detail="项目不存在")
    return ApiResponse(success=True, data=record.data)


@router.put("/{project_id}", response_model=ApiResponse)
def update_project(project_id: str, req: ProjectCreateRequest, db: Session = Depends(get_db)):
    record = crud.get_project(db, project_id)
    if not record:
        raise HTTPException(status_code=404, detail="项目不存在")
    profile = ProjectProfile(project_id=project_id, **req.model_dump())
    updated = crud.update_project(db, project_id, data=profile.model_dump(mode="json"))
    return ApiResponse(success=True, data=updated.data)


@router.delete("/{project_id}", response_model=ApiResponse)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    ok = crud.delete_project(db, project_id)
    if not ok:
        raise HTTPException(status_code=404, detail="项目不存在")
    return ApiResponse(success=True, message="已删除")
