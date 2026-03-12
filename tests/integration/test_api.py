"""FastAPI API 集成测试。"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from backend.db.orm_models import Base
from backend.main import create_app
from backend.api.deps import get_db


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["success"] is True


def test_create_and_get_project(client):
    payload = {
        "project_name": "智慧园区",
        "bidder_name": "科技公司",
        "tender_org": "某市政府",
        "project_type": "服务类",
    }
    resp = client.post("/api/v1/projects", json=payload)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["project_name"] == "智慧园区"
    project_id = data["project_id"]

    resp2 = client.get(f"/api/v1/projects/{project_id}")
    assert resp2.status_code == 200
    assert resp2.json()["data"]["project_id"] == project_id


def test_list_projects_empty(client):
    resp = client.get("/api/v1/projects")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


def test_upload_file(client, tmp_path):
    # 先创建项目
    resp = client.post("/api/v1/projects", json={
        "project_name": "test", "bidder_name": "b", "tender_org": "t", "project_type": "服务类"
    })
    project_id = resp.json()["data"]["project_id"]

    # 上传文件
    content = b"This is test content"
    resp2 = client.post(
        f"/api/v1/files/upload/{project_id}",
        files={"file": ("test.txt", content, "text/plain")},
        data={"file_type": "knowledge"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True


def test_trigger_ppt_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_ppt", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/ppt/{project_id}",
        json={"bid_file": "bid_document.docx", "ppt_template_file": "template.pptx", "page_limit": 15},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_ppt_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/ppt/nonexistent_project_id",
        json={"bid_file": "bid_document.docx"},
    )
    assert resp.status_code == 404


def test_trigger_review_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_review", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/review/{project_id}",
        json={"bid_file": "bid_document.docx", "review_rules_file": "review_rules.md"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_review_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/review/nonexistent_project_id",
        json={"bid_file": "bid_document.docx"},
    )
    assert resp.status_code == 404


def test_trigger_rewrite_creates_task(client):
    resp = client.post("/api/v1/projects", json={
        "project_name": "test_rewrite", "bidder_name": "b",
        "tender_org": "t", "project_type": "服务类",
    })
    project_id = resp.json()["data"]["project_id"]

    resp2 = client.post(
        f"/api/v1/tasks/rewrite/{project_id}",
        json={"section_id": "sec_001", "issue_ids": [], "bid_file": "bid_document.docx"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["success"] is True
    assert "task_id" in resp2.json()["data"]


def test_trigger_rewrite_404_unknown_project(client):
    resp = client.post(
        "/api/v1/tasks/rewrite/nonexistent_project_id",
        json={"section_id": "s1", "issue_ids": []},
    )
    assert resp.status_code == 404
