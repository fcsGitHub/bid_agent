"""数据库层单元测试。"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.db.orm_models import Base, ProjectRecord, TaskRecord
from backend.db.crud import (
    create_project, get_project, create_task, get_task,
    update_task_status, list_tasks_by_project,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_create_and_get_project(db_session):
    proj = create_project(db_session, project_id="p1", name="测试项目", data={"bidder": "A公司"})
    result = get_project(db_session, "p1")
    assert result is not None
    assert result.name == "测试项目"


def test_create_task(db_session):
    create_project(db_session, project_id="p1", name="测试项目", data={})
    task = create_task(db_session, task_id="t1", project_id="p1", workflow="generate_bid_doc")
    assert task.status == "pending"
    assert task.cancel_requested is False


def test_update_task_status(db_session):
    create_project(db_session, project_id="p1", name="test", data={})
    create_task(db_session, task_id="t1", project_id="p1", workflow="generate_bid_doc")
    update_task_status(db_session, "t1", status="running", progress=20, current_step="解析模板")
    task = get_task(db_session, "t1")
    assert task.status == "running"
    assert task.progress == 20


def test_list_tasks_by_project(db_session):
    create_project(db_session, project_id="p1", name="test", data={})
    create_task(db_session, task_id="t1", project_id="p1", workflow="generate_bid_doc")
    create_task(db_session, task_id="t2", project_id="p1", workflow="review_bid_doc")
    tasks = list_tasks_by_project(db_session, "p1")
    assert len(tasks) == 2
