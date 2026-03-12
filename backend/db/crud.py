"""任务与项目状态 CRUD 操作。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.db.orm_models import ProjectRecord, TaskRecord


# ── Project ──────────────────────────────────────────────────────────────────


def create_project(
    db: Session, project_id: str, name: str, data: dict
) -> ProjectRecord:
    record = ProjectRecord(project_id=project_id, name=name, data=data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_project(db: Session, project_id: str) -> Optional[ProjectRecord]:
    return db.get(ProjectRecord, project_id)


def list_projects(db: Session) -> list[ProjectRecord]:
    return db.query(ProjectRecord).order_by(ProjectRecord.created_at.desc()).all()


def update_project(db: Session, project_id: str, data: dict) -> Optional[ProjectRecord]:
    record = db.get(ProjectRecord, project_id)
    if record is None:
        return None
    record.data = data
    record.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def delete_project(db: Session, project_id: str) -> bool:
    record = db.get(ProjectRecord, project_id)
    if record is None:
        return False
    db.delete(record)
    db.commit()
    return True


# ── Task ─────────────────────────────────────────────────────────────────────


def create_task(
    db: Session, task_id: str, project_id: str, workflow: str
) -> TaskRecord:
    record = TaskRecord(task_id=task_id, project_id=project_id, workflow=workflow)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_task(db: Session, task_id: str) -> Optional[TaskRecord]:
    return db.get(TaskRecord, task_id)


def list_tasks_by_project(db: Session, project_id: str) -> list[TaskRecord]:
    return (
        db.query(TaskRecord)
        .filter(TaskRecord.project_id == project_id)
        .order_by(TaskRecord.created_at.desc())
        .all()
    )


def update_task_status(
    db: Session,
    task_id: str,
    status: str,
    progress: int = 0,
    current_step: str = "",
    error: Optional[str] = None,
    result: Optional[dict] = None,
) -> Optional[TaskRecord]:
    record = db.get(TaskRecord, task_id)
    if record is None:
        return None
    record.status = status
    record.progress = progress
    record.current_step = current_step
    record.error = error
    record.result = result
    record.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def append_task_log(db: Session, task_id: str, log_line: str) -> None:
    record = db.get(TaskRecord, task_id)
    if record is None:
        return
    logs = list(record.logs or [])
    logs.append(f"[{datetime.utcnow().isoformat()}] {log_line}")
    record.logs = logs
    record.updated_at = datetime.utcnow()
    db.commit()


def request_task_cancel(db: Session, task_id: str) -> bool:
    record = db.get(TaskRecord, task_id)
    if record is None:
        return False
    record.cancel_requested = True
    record.updated_at = datetime.utcnow()
    db.commit()
    return True


def is_cancel_requested(db: Session, task_id: str) -> bool:
    record = db.get(TaskRecord, task_id)
    return record.cancel_requested if record else False
