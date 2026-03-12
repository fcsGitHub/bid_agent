# 辅助竞标 Agent 系统 MVP — Phase 1 实现计划

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建竞标文档生成系统核心骨架：数据模型、RAG知识库、模板解析、Workflow A（文档生成）、基础 FastAPI 服务，形成可端到端运行的 MVP Phase 1。

**Architecture:** LangGraph 0.2.x StateGraph 定义 Workflow A（6节点线性流）。LLM 调用统一走 openai SDK + 可配置 base_url，支持 Ollama/vLLM/SGLang/国内 API。FAISS + bge-m3 本地向量检索，FlagEmbedding reranker。SQLite 存任务状态，workspace/ 存所有中间产物。

**Tech Stack:** Python 3.11, FastAPI 0.111+, LangGraph 0.2.x, openai SDK 1.40+, FAISS-CPU, sentence-transformers (bge-m3), FlagEmbedding (reranker), python-docx, docxtpl, python-pptx, SQLAlchemy 2.0, Pydantic v2, pytest + pytest-asyncio

**Spec:** `docs/superpowers/specs/2026-03-11-bid-agent-design.md`

---

## Chunk 1: 项目初始化与配置

### Task 1: 初始化项目结构与依赖

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `README.md`
- Create: `config/settings.py`
- Create: `config/__init__.py`

- [ ] **Step 1: 创建 pyproject.toml**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "writing-agent"
version = "0.1.0"
description = "辅助竞标 Agent 系统"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.111.0",
    "uvicorn[standard]>=0.30.0",
    "langgraph>=0.2.0",
    "langchain-core>=0.2.0",
    "openai>=1.40.0",
    "python-docx>=1.1.0",
    "docxtpl>=0.16.7",
    "python-pptx>=0.6.23",
    "faiss-cpu>=1.8.0",
    "sentence-transformers>=3.0.0",
    "FlagEmbedding>=1.2.10",
    "sqlalchemy>=2.0.0",
    "pydantic>=2.7.0",
    "pydantic-settings>=2.3.0",
    "aiofiles>=23.2.1",
    "python-multipart>=0.0.9",
    "jinja2>=3.1.4",
    "pypdf>=4.0.0",
    "markdown-it-py>=3.0.0",
    "websockets>=12.0",
    "httpx>=0.27.0",
    "tenacity>=8.3.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.2.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=5.0.0",
    "httpx>=0.27.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.hatch.build.targets.wheel]
packages = ["backend", "config"]
```

- [ ] **Step 2: 创建 .env.example**

```bash
# LLM 配置（OpenAI-compatible）
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:14b

# Embedding 配置
EMBEDDING_TYPE=local
# local: 使用本地 bge-m3 模型
# api: 使用 OpenAI-compatible embedding API
EMBEDDING_BASE_URL=http://localhost:11434/v1
EMBEDDING_API_KEY=ollama
EMBEDDING_MODEL=bge-m3
EMBEDDING_LOCAL_MODEL_PATH=BAAI/bge-m3

# Reranker 配置
RERANKER_MODEL_PATH=BAAI/bge-reranker-v2-m3
RERANKER_ENABLED=true

# 数据库
DATABASE_URL=sqlite:///./writing_agent.db

# 工作区
WORKSPACE_DIR=./workspace

# 服务
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=["http://localhost:5173","http://localhost:3000"]

# RAG 参数
RAG_CHUNK_SIZE=512
RAG_CHUNK_OVERLAP=64
RAG_TOP_K=8
RAG_RERANK_TOP_N=4
```

- [ ] **Step 3: 创建 .gitignore**

```
__pycache__/
*.py[cod]
*.egg-info/
dist/
.env
workspace/
*.db
*.faiss
*.pkl
node_modules/
frontend/dist/
.venv/
venv/
```

- [ ] **Step 4: 创建 config/__init__.py**

空文件。

- [ ] **Step 5: 创建 config/settings.py**

```python
"""全局配置，通过 Pydantic Settings 从环境变量读取。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:14b"

    # Embedding
    embedding_type: Literal["local", "api"] = "local"
    embedding_base_url: str = "http://localhost:11434/v1"
    embedding_api_key: str = "ollama"
    embedding_model: str = "bge-m3"
    embedding_local_model_path: str = "BAAI/bge-m3"

    # Reranker
    reranker_model_path: str = "BAAI/bge-reranker-v2-m3"
    reranker_enabled: bool = True

    # Database
    database_url: str = "sqlite:///./writing_agent.db"

    # Workspace
    workspace_dir: Path = Path("./workspace")

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # RAG
    rag_chunk_size: int = 512
    rag_chunk_overlap: int = 64
    rag_top_k: int = 8
    rag_rerank_top_n: int = 4

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return json.loads(v)
        return v

    def workspace_for(self, project_id: str) -> Path:
        """返回项目工作区路径，自动创建子目录。"""
        base = self.workspace_dir / project_id
        for subdir in ("inputs", "inputs/knowledge", "vector_store", "drafts", "outputs"):
            (base / subdir).mkdir(parents=True, exist_ok=True)
        return base


settings = Settings()
```

- [ ] **Step 6: 验证配置可正常导入**

```bash
cd D:\project\writing_agent
python -c "from config.settings import settings; print(settings.llm_model)"
```

预期输出：`qwen2.5:14b`（或 .env 中设定的值）

- [ ] **Step 7: 安装依赖**

```bash
pip install -e ".[dev]"
```

---

## Chunk 2: 数据模型

### Task 2: 创建所有 Pydantic 数据模型

**Files:**
- Create: `backend/__init__.py`
- Create: `backend/models/__init__.py`
- Create: `backend/models/project.py`
- Create: `backend/models/template.py`
- Create: `backend/models/rag.py`
- Create: `backend/models/generation.py`
- Create: `backend/models/review.py`
- Create: `backend/models/ppt.py`
- Create: `backend/models/workflow.py`
- Create: `tests/__init__.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/unit/test_models.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/conftest.py`：
```python
import pytest
from pathlib import Path

@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    for d in ("inputs", "inputs/knowledge", "vector_store", "drafts", "outputs"):
        (tmp_path / d).mkdir(parents=True)
    return tmp_path
```

创建 `tests/unit/test_models.py`：
```python
"""数据模型单元测试。"""

from datetime import date, datetime
from backend.models.project import ProjectProfile, OutlineItem
from backend.models.template import TemplateSection, TemplateSchema
from backend.models.rag import EvidenceChunk
from backend.models.generation import DraftSection
from backend.models.review import ReviewIssue, ReviewReport, IssueSeverity, IssueCategory
from backend.models.ppt import SlideSpec
from backend.models.workflow import GenerateBidDocState, ReviewBidDocState, BidToPptState


def test_project_profile_creation():
    p = ProjectProfile(
        project_id="proj_001",
        project_name="某市智慧园区项目",
        bidder_name="科技有限公司",
        tender_org="某市住建局",
        project_type="服务类",
    )
    assert p.project_id == "proj_001"
    assert p.special_requirements == []


def test_outline_item_nested():
    child = OutlineItem(
        item_id="1.1", title="系统架构", level=2,
        writing_instruction="描述整体架构", key_points=["微服务", "云原生"]
    )
    parent = OutlineItem(
        item_id="1", title="技术方案", level=1,
        writing_instruction="技术方案总章", key_points=[], children=[child]
    )
    assert len(parent.children) == 1
    assert parent.children[0].item_id == "1.1"


def test_template_section_hierarchy():
    child = TemplateSection(
        section_id="s1.1", title="1.1 背景", level=2,
        content_hint="", is_fixed=False, has_table=False,
        table_headers=[], style_anchor="Heading 2"
    )
    section = TemplateSection(
        section_id="s1", title="1 概述", level=1,
        content_hint="", is_fixed=False, has_table=False,
        table_headers=[], style_anchor="Heading 1",
        children=[child]
    )
    assert section.children[0].section_id == "s1.1"


def test_evidence_chunk():
    chunk = EvidenceChunk(
        chunk_id="c1", source_file="company_profile.docx",
        content="公司成立于2010年，具有...", relevance_score=0.85
    )
    assert chunk.rerank_score is None


def test_draft_section_defaults():
    draft = DraftSection(
        section_id="s1", title="技术方案",
        content="本项目采用微服务架构...", token_usage=500
    )
    assert draft.status == "draft"
    assert draft.unresolved_items == []
    assert draft.evidence_refs == []


def test_review_issue():
    issue = ReviewIssue(
        issue_id="i001",
        severity=IssueSeverity.FATAL,
        category=IssueCategory.COMPLETENESS,
        location="第3章 > 第1节",
        description="缺少资质证书列表",
        suggestion="补充 ISO 认证、安全生产许可证等",
        auto_fixable=False,
    )
    assert issue.severity == "fatal"


def test_review_report_summary():
    issues = [
        ReviewIssue(
            issue_id="i001", severity=IssueSeverity.FATAL,
            category=IssueCategory.FATAL_RISK, location="第1章",
            description="废标项", suggestion="修正", auto_fixable=False,
        )
    ]
    report = ReviewReport(
        report_id="r001", bid_file="bid.docx",
        created_at=datetime.now(), issues=issues,
        summary={IssueSeverity.FATAL: 1}, fatal_count=1, pass_rate=0.0
    )
    assert report.fatal_count == 1


def test_slide_spec():
    slide = SlideSpec(
        slide_index=0, layout_name="标题幻灯片",
        title="项目汇报", body_points=["要点1", "要点2"],
        has_table=False, speaker_notes="", source_section_id="outline_0"
    )
    assert slide.slide_index == 0


def test_generate_bid_doc_state_defaults():
    state = GenerateBidDocState(
        task_id="t1", project_id="p1",
        project_profile=ProjectProfile(
            project_id="p1", project_name="test",
            bidder_name="bider", tender_org="org", project_type="服务类"
        ),
        status="pending", progress=0, logs=[], cancel_requested=False,
        draft_sections=[], unresolved_items=[],
    )
    assert state["template_schema"] is None
    assert state["cancel_requested"] is False
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_models.py -v
```

预期：`ImportError`（模块不存在）

- [ ] **Step 3: 创建 backend/__init__.py 和 backend/models/__init__.py**

空文件。

- [ ] **Step 4: 创建 backend/models/project.py**

```python
"""项目信息和大纲相关数据模型。"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field


class ProjectProfile(BaseModel):
    """竞标项目基本信息。"""

    project_id: str
    project_name: str
    bidder_name: str
    tender_org: str
    project_type: str
    budget: Optional[float] = None
    deadline: Optional[date] = None
    special_requirements: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class OutlineItem(BaseModel):
    """竞标文件大纲单元，对应 outline.json 的元素。"""

    item_id: str
    title: str
    level: int
    writing_instruction: str = ""
    key_points: list[str] = Field(default_factory=list)
    word_limit: Optional[int] = None
    children: list["OutlineItem"] = Field(default_factory=list)
```

- [ ] **Step 5: 创建 backend/models/template.py**

```python
"""模板解析结果数据模型。"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class TemplateSection(BaseModel):
    """模板中的单个章节节点。"""

    section_id: str
    title: str
    level: int
    content_hint: str = ""
    is_fixed: bool = False
    has_table: bool = False
    table_headers: list[str] = Field(default_factory=list)
    # Word 段落样式名称，如 "Heading 1"、"正文"、"表格内容"
    style_anchor: str = "Normal"
    parent_id: Optional[str] = None
    children: list["TemplateSection"] = Field(default_factory=list)


class TemplateSchema(BaseModel):
    """解析后的完整模板结构。"""

    template_id: str
    file_path: str
    doc_type: Literal["bid_doc", "ppt"]
    sections: list[TemplateSection] = Field(default_factory=list)
    # 文档全局样式：font_family, font_size, line_spacing, heading_styles
    global_styles: dict[str, Any] = Field(default_factory=dict)
    # 模板中的占位符列表，如 ["{{项目名称}}", "{{投标单位}}"]
    placeholders: list[str] = Field(default_factory=list)
```

- [ ] **Step 6: 创建 backend/models/rag.py**

```python
"""RAG 检索结果数据模型。"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class EvidenceChunk(BaseModel):
    """RAG 检索返回的证据片段。"""

    chunk_id: str
    source_file: str
    page_num: Optional[int] = None
    content: str
    relevance_score: float
    rerank_score: Optional[float] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
```

- [ ] **Step 7: 创建 backend/models/generation.py**

```python
"""章节生成结果数据模型。"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from backend.models.rag import EvidenceChunk


class DraftSection(BaseModel):
    """单个章节的生成草稿。"""

    section_id: str
    title: str
    content: str = ""
    evidence_refs: list[EvidenceChunk] = Field(default_factory=list)
    unresolved_items: list[str] = Field(default_factory=list)
    token_usage: int = 0
    status: Literal["draft", "confirmed", "rewrite_needed", "failed"] = "draft"
    error_message: Optional[str] = None
```

- [ ] **Step 8: 创建 backend/models/review.py**

```python
"""校核报告相关数据模型。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class IssueSeverity(str, Enum):
    FATAL = "fatal"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IssueCategory(str, Enum):
    COMPLETENESS = "completeness"
    CONSISTENCY = "consistency"
    COMPLIANCE = "compliance"
    EVIDENCE = "evidence"
    FORMAT = "format"
    FATAL_RISK = "fatal_risk"


class ReviewIssue(BaseModel):
    """单个校核问题。"""

    issue_id: str
    severity: IssueSeverity
    category: IssueCategory
    location: str
    description: str
    evidence: Optional[str] = None
    suggestion: str
    # True 表示可通过 POST /tasks/rewrite/{project_id} 自动修复（Phase 2）
    # MVP 阶段前端仅展示此标记
    auto_fixable: bool = False


class ReviewReport(BaseModel):
    """完整校核报告。"""

    report_id: str
    bid_file: str
    created_at: datetime
    issues: list[ReviewIssue]
    summary: dict[IssueSeverity, int]
    fatal_count: int
    pass_rate: float
```

- [ ] **Step 9: 创建 backend/models/ppt.py**

```python
"""PPT 生成相关数据模型。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class SlideSpec(BaseModel):
    """单张幻灯片规格。"""

    slide_index: int
    layout_name: str
    title: str
    body_points: list[str] = Field(default_factory=list)
    has_table: bool = False
    table_data: Optional[list[list[str]]] = None
    speaker_notes: str = ""
    # Workflow C extract_outline 步骤本地分配的章节 ID，与 Workflow A 无关
    source_section_id: str = ""
```

- [ ] **Step 10: 创建 backend/models/workflow.py**

```python
"""LangGraph 工作流状态类型定义。"""

from __future__ import annotations

from typing import Optional, TypedDict

from backend.models.generation import DraftSection
from backend.models.project import OutlineItem, ProjectProfile
from backend.models.ppt import SlideSpec
from backend.models.review import ReviewReport
from backend.models.template import TemplateSchema


class BaseWorkflowState(TypedDict, total=False):
    """所有工作流共享的基础状态字段。"""

    task_id: str
    project_id: str
    project_profile: ProjectProfile
    status: str  # pending/running/completed/failed/cancelled
    error: Optional[str]
    progress: int  # 0-100
    logs: list[str]
    cancel_requested: bool  # 协作式取消标志


class GenerateBidDocState(BaseWorkflowState):
    """Workflow A：generate_bid_doc 状态。"""

    template_schema: Optional[TemplateSchema]
    outline: Optional[list[OutlineItem]]
    draft_sections: list[DraftSection]
    unresolved_items: list[str]
    output_docx_path: Optional[str]
    generation_report: Optional[dict]


class ReviewBidDocState(BaseWorkflowState):
    """Workflow B：review_bid_doc 状态。"""

    bid_file_path: str
    review_rules: Optional[str]
    all_issues: list  # 合并前的原始 issue 列表
    review_report: Optional[ReviewReport]
    output_report_json: Optional[str]
    output_report_md: Optional[str]


class BidToPptState(BaseWorkflowState):
    """Workflow C：bid_to_ppt 状态。"""

    bid_file_path: str
    ppt_template_path: str
    page_limit: int
    slide_specs: list[SlideSpec]
    output_pptx_path: Optional[str]
    ppt_outline: Optional[dict]
```

- [ ] **Step 11: 运行测试，确认通过**

```bash
pytest tests/unit/test_models.py -v
```

预期：所有测试 PASS

- [ ] **Step 12: Commit**

```bash
git init
git add .
git commit -m "feat: project setup, config, and all Pydantic data models"
```

---

## Chunk 3: 数据库层

### Task 3: SQLite 持久化（任务状态）

**Files:**
- Create: `backend/db/__init__.py`
- Create: `backend/db/database.py`
- Create: `backend/db/orm_models.py`
- Create: `backend/db/crud.py`
- Create: `tests/unit/test_db.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/unit/test_db.py`：
```python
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
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_db.py -v
```

预期：`ImportError`

- [ ] **Step 3: 创建 backend/db/database.py**

```python
"""SQLite 数据库引擎与 Session 工厂。"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from config.settings import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # SQLite 多线程支持
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Session:
    """FastAPI 依赖注入用的数据库 Session 生成器。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """创建所有表（仅首次运行需要）。"""
    from backend.db.orm_models import Base
    Base.metadata.create_all(bind=engine)
```

- [ ] **Step 4: 创建 backend/db/orm_models.py**

```python
"""SQLAlchemy ORM 表定义。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProjectRecord(Base):
    """项目记录表。"""

    __tablename__ = "projects"

    project_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, default=dict)  # ProjectProfile JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class TaskRecord(Base):
    """任务记录表。"""

    __tablename__ = "tasks"

    task_id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, nullable=False)
    workflow: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="pending")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str] = mapped_column(String, default="")
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    logs: Mapped[list] = mapped_column(JSON, default=list)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
```

- [ ] **Step 5: 创建 backend/db/crud.py**

```python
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
```

- [ ] **Step 6: 运行测试，确认通过**

```bash
pytest tests/unit/test_db.py -v
```

预期：所有测试 PASS

- [ ] **Step 7: Commit**

```bash
git add backend/db/ tests/unit/test_db.py
git commit -m "feat: SQLite database layer with project and task CRUD"
```

---

## Chunk 4: LLM 客户端与文件输出工具

### Task 4: LLM / Embedding 统一客户端

**Files:**
- Create: `backend/tools/__init__.py`
- Create: `backend/tools/llm_client.py`
- Create: `tests/unit/test_llm_client.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/unit/test_llm_client.py`：
```python
"""LLM 客户端单元测试（使用 mock，不需要真实 API）。"""

from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from backend.tools.llm_client import LLMClient


@pytest.fixture
def client():
    return LLMClient(base_url="http://localhost:11434/v1", api_key="test", model="test-model")


@pytest.mark.asyncio
async def test_chat_returns_string(client):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "生成的内容"
    with patch.object(client._client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await client.chat([{"role": "user", "content": "测试"}])
    assert result == "生成的内容"


@pytest.mark.asyncio
async def test_chat_retries_on_error(client):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "ok"
    call_count = 0
    async def failing_then_success(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise Exception("rate limit")
        return mock_response
    with patch.object(client._client.chat.completions, "create", new=failing_then_success):
        result = await client.chat([{"role": "user", "content": "test"}])
    assert result == "ok"
    assert call_count == 2


def test_embed_local_model_loads(tmp_path):
    """本地 embedding 模型加载测试（mock SentenceTransformer）。"""
    with patch("backend.tools.llm_client.SentenceTransformer") as mock_st:
        mock_instance = MagicMock()
        mock_instance.encode.return_value = [[0.1, 0.2, 0.3]]
        mock_st.return_value = mock_instance
        from backend.tools.llm_client import LocalEmbedder
        embedder = LocalEmbedder("BAAI/bge-m3")
        result = embedder.embed(["test text"])
    assert len(result) == 1
    assert len(result[0]) == 3
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_llm_client.py -v
```

- [ ] **Step 3: 创建 backend/tools/__init__.py**

空文件。

- [ ] **Step 4: 创建 backend/tools/llm_client.py**

```python
"""统一 LLM 和 Embedding 调用封装。

LLM：通过 openai SDK + base_url 支持 Ollama/vLLM/SGLang/国内 API。
Embedding：支持本地 sentence-transformers 和 API 两种模式。
重试：tenacity 指数退避，最多 3 次。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from openai import AsyncOpenAI
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

_RETRY_EXCEPTIONS = (Exception,)  # 生产中可缩小到具体网络/速率异常
_MAX_RETRIES = 3
_WAIT_MIN = 1
_WAIT_MAX = 8


class LLMClient:
    """OpenAI-compatible LLM 调用客户端，支持流式和非流式。"""

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    async def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """发送聊天请求，返回回复文本。自动重试。"""
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(_MAX_RETRIES),
            wait=wait_exponential(multiplier=1, min=_WAIT_MIN, max=_WAIT_MAX),
            retry=retry_if_exception_type(_RETRY_EXCEPTIONS),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                return resp.choices[0].message.content or ""

    async def embed_via_api(
        self, texts: list[str], model: Optional[str] = None
    ) -> list[list[float]]:
        """通过 API 获取文本向量（API embedding 模式）。"""
        resp = await self._client.embeddings.create(
            model=model or self.model,
            input=texts,
        )
        return [item.embedding for item in resp.data]


class LocalEmbedder:
    """本地 sentence-transformers 模型 Embedding（同步，适合批量）。"""

    def __init__(self, model_path: str) -> None:
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(model_path)
        logger.info("LocalEmbedder loaded: %s", model_path)

    def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()


class LocalReranker:
    """本地 FlagEmbedding Reranker（同步）。"""

    def __init__(self, model_path: str) -> None:
        from FlagEmbedding import FlagReranker
        self._reranker = FlagReranker(model_path, use_fp16=True)
        logger.info("LocalReranker loaded: %s", model_path)

    def rerank(self, query: str, passages: list[str]) -> list[float]:
        """返回每个 passage 的 rerank 分数列表。"""
        pairs = [[query, p] for p in passages]
        scores = self._reranker.compute_score(pairs)
        if isinstance(scores, float):
            return [scores]
        return list(scores)


def build_llm_client(settings) -> LLMClient:
    """从配置构建 LLM 客户端。"""
    return LLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )


def build_embedder(settings) -> LocalEmbedder | LLMClient:
    """从配置构建 Embedder（本地或 API）。"""
    if settings.embedding_type == "local":
        return LocalEmbedder(settings.embedding_local_model_path)
    return LLMClient(
        base_url=settings.embedding_base_url,
        api_key=settings.embedding_api_key,
        model=settings.embedding_model,
    )
```

- [ ] **Step 5: 运行测试，确认通过**

```bash
pytest tests/unit/test_llm_client.py -v
```

- [ ] **Step 6: Commit**

```bash
git add backend/tools/ tests/unit/test_llm_client.py
git commit -m "feat: LLM/embedding unified client with retry"
```

---

## Chunk 5: RAG 工具

### Task 5: FAISS 知识库构建与检索

**Files:**
- Create: `backend/tools/rag_tools.py`
- Create: `tests/unit/test_rag_tools.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/unit/test_rag_tools.py`：
```python
"""RAG 工具单元测试。"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.tools.rag_tools import RAGStore, chunk_text, load_document_text
from backend.models.rag import EvidenceChunk


def test_chunk_text_basic():
    text = "a" * 1000
    chunks = chunk_text(text, chunk_size=200, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 220 for c in chunks)


def test_chunk_text_short():
    text = "短文本"
    chunks = chunk_text(text, chunk_size=512, overlap=64)
    assert chunks == ["短文本"]


def test_load_document_text_txt(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("这是测试文本", encoding="utf-8")
    text = load_document_text(f)
    assert "测试文本" in text


def test_load_document_text_md(tmp_path):
    f = tmp_path / "test.md"
    f.write_text("# 标题\n正文内容", encoding="utf-8")
    text = load_document_text(f)
    assert "正文内容" in text


def test_rag_store_ingest_and_retrieve(tmp_path):
    """使用 mock embedder 测试 ingest 和 retrieve 流程。"""
    import numpy as np

    mock_embedder = MagicMock()
    # 返回固定维度的向量
    mock_embedder.embed.return_value = [
        np.random.rand(384).tolist() for _ in range(3)
    ]

    store = RAGStore(
        index_dir=tmp_path / "vector_store",
        embedder=mock_embedder,
        reranker=None,
    )

    docs = [
        {"content": "公司具有ISO 9001认证", "source": "cert.docx", "chunk_id": "c1"},
        {"content": "项目实施团队共20人", "source": "team.docx", "chunk_id": "c2"},
        {"content": "合同金额500万元", "source": "contract.docx", "chunk_id": "c3"},
    ]
    store.add_chunks(docs)
    store.save()

    # 重新加载
    store2 = RAGStore(index_dir=tmp_path / "vector_store", embedder=mock_embedder, reranker=None)
    store2.load()

    mock_embedder.embed.return_value = [np.random.rand(384).tolist()]
    results = store2.retrieve("ISO认证", top_k=2)
    assert len(results) <= 2
    assert all(isinstance(r, EvidenceChunk) for r in results)
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_rag_tools.py -v
```

- [ ] **Step 3: 创建 backend/tools/rag_tools.py**

```python
"""RAG 知识库工具：文档加载、切分、FAISS 索引构建与检索。

支持文件类型：.txt, .md, .docx, .pdf
Embedding：本地 LocalEmbedder 或 API（通过 embed() 接口统一）
Reranker：可选 LocalReranker
"""

from __future__ import annotations

import json
import logging
import pickle
from pathlib import Path
from typing import Any, Optional, Protocol

import faiss
import numpy as np

from backend.models.rag import EvidenceChunk

logger = logging.getLogger(__name__)


# ── 文档加载 ──────────────────────────────────────────────────────────────────


def load_document_text(file_path: Path) -> str:
    """从文件加载纯文本，支持 txt/md/docx/pdf。"""
    suffix = file_path.suffix.lower()
    if suffix in (".txt", ".md"):
        return file_path.read_text(encoding="utf-8")
    if suffix == ".docx":
        from docx import Document
        doc = Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(file_path))
        return "\n".join(
            page.extract_text() or "" for page in reader.pages
        )
    raise ValueError(f"不支持的文件类型: {suffix}")


def chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """按字符数切分文本，保留重叠。"""
    if len(text) <= chunk_size:
        return [text] if text.strip() else []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


# ── Embedder 协议（鸭子类型） ──────────────────────────────────────────────────


class EmbedderProtocol(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


# ── RAGStore ──────────────────────────────────────────────────────────────────


class RAGStore:
    """FAISS 向量库封装，管理 ingest / save / load / retrieve。"""

    def __init__(
        self,
        index_dir: Path,
        embedder: EmbedderProtocol,
        reranker: Any = None,
        dim: int = 1024,  # bge-m3 默认维度
    ) -> None:
        self._index_dir = Path(index_dir)
        self._index_dir.mkdir(parents=True, exist_ok=True)
        self._embedder = embedder
        self._reranker = reranker
        self._dim = dim
        self._index: Optional[faiss.Index] = None
        self._chunks: list[dict] = []  # 对应 FAISS 向量的元数据

    @property
    def _index_path(self) -> Path:
        return self._index_dir / "index.faiss"

    @property
    def _meta_path(self) -> Path:
        return self._index_dir / "meta.pkl"

    def is_built(self) -> bool:
        return self._index_path.exists() and self._meta_path.exists()

    def add_chunks(self, chunks: list[dict]) -> None:
        """将 chunk 列表（含 content/source/chunk_id 字段）添加到索引。"""
        texts = [c["content"] for c in chunks]
        vectors = np.array(self._embedder.embed(texts), dtype=np.float32)

        if self._index is None:
            dim = vectors.shape[1]
            self._dim = dim
            self._index = faiss.IndexFlatIP(dim)  # 内积 = 余弦（归一化向量）

        faiss.normalize_L2(vectors)
        self._index.add(vectors)
        self._chunks.extend(chunks)
        logger.info("Added %d chunks, total: %d", len(chunks), len(self._chunks))

    def save(self) -> None:
        if self._index is None:
            return
        faiss.write_index(self._index, str(self._index_path))
        with open(self._meta_path, "wb") as f:
            pickle.dump(self._chunks, f)
        logger.info("RAGStore saved to %s", self._index_dir)

    def load(self) -> None:
        if not self.is_built():
            raise FileNotFoundError(f"向量索引不存在：{self._index_dir}")
        self._index = faiss.read_index(str(self._index_path))
        with open(self._meta_path, "rb") as f:
            self._chunks = pickle.load(f)
        logger.info("RAGStore loaded, %d chunks", len(self._chunks))

    def retrieve(
        self, query: str, top_k: int = 8, rerank_top_n: int = 4
    ) -> list[EvidenceChunk]:
        """检索 + 可选 rerank，返回 EvidenceChunk 列表。"""
        if self._index is None or self._index.ntotal == 0:
            return []

        q_vec = np.array(self._embedder.embed([query]), dtype=np.float32)
        faiss.normalize_L2(q_vec)
        scores, indices = self._index.search(q_vec, min(top_k, self._index.ntotal))

        results: list[EvidenceChunk] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            chunk = self._chunks[idx]
            results.append(
                EvidenceChunk(
                    chunk_id=chunk.get("chunk_id", str(idx)),
                    source_file=chunk.get("source", ""),
                    page_num=chunk.get("page_num"),
                    content=chunk["content"],
                    relevance_score=float(score),
                    metadata=chunk.get("metadata", {}),
                )
            )

        if self._reranker and results:
            passages = [r.content for r in results]
            rerank_scores = self._reranker.rerank(query, passages)
            for r, rs in zip(results, rerank_scores):
                r.rerank_score = rs
            results.sort(key=lambda x: x.rerank_score or 0, reverse=True)
            results = results[:rerank_top_n]

        return results


# ── 高阶：从目录 ingest ────────────────────────────────────────────────────────


def ingest_directory(
    knowledge_dir: Path,
    store: RAGStore,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> int:
    """将目录下所有支持的文件 ingest 进 RAGStore，返回 chunk 总数。"""
    supported = {".txt", ".md", ".docx", ".pdf"}
    all_chunks: list[dict] = []
    for file_path in sorted(knowledge_dir.rglob("*")):
        if file_path.suffix.lower() not in supported:
            continue
        try:
            text = load_document_text(file_path)
            chunks = chunk_text(text, chunk_size=chunk_size, overlap=chunk_overlap)
            for i, chunk in enumerate(chunks):
                all_chunks.append({
                    "chunk_id": f"{file_path.stem}_{i}",
                    "source": file_path.name,
                    "content": chunk,
                    "metadata": {"file_path": str(file_path)},
                })
        except Exception as e:
            logger.warning("跳过文件 %s: %s", file_path, e)

    if all_chunks:
        store.add_chunks(all_chunks)
        store.save()
    return len(all_chunks)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_rag_tools.py -v
```

- [ ] **Step 5: Commit**

```bash
git add backend/tools/rag_tools.py tests/unit/test_rag_tools.py
git commit -m "feat: RAG tools with FAISS ingest, save/load, retrieve, and reranking"
```

---

## Chunk 6: 模板工具与文件输出工具

### Task 6: docx 模板解析

**Files:**
- Create: `backend/tools/template_tools.py`
- Create: `tests/unit/test_template_tools.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/unit/test_template_tools.py`：
```python
"""模板解析工具单元测试。"""

import pytest
from pathlib import Path
from docx import Document
from docx.shared import Pt

from backend.tools.template_tools import parse_docx_template, extract_placeholders
from backend.models.template import TemplateSchema, TemplateSection


def _make_sample_docx(path: Path) -> Path:
    """创建一个包含多级标题和占位符的示例 docx。"""
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("{{项目名称}}是本次竞标的核心项目。")
    doc.add_heading("1.1 背景与意义", level=2)
    doc.add_paragraph("请在此处描述项目背景。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("{{投标单位}}的技术方案如下：")
    doc.save(str(path))
    return path


def test_parse_docx_template(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))

    assert isinstance(schema, TemplateSchema)
    assert schema.doc_type == "bid_doc"
    assert len(schema.sections) >= 2
    # 第一章应该有子节
    first = schema.sections[0]
    assert "第一章" in first.title or "项目概述" in first.title
    assert first.level == 1


def test_extract_placeholders(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))
    assert "{{项目名称}}" in schema.placeholders
    assert "{{投标单位}}" in schema.placeholders


def test_section_style_anchor(tmp_path):
    docx_path = _make_sample_docx(tmp_path / "template.docx")
    schema = parse_docx_template(str(docx_path))
    for section in schema.sections:
        assert section.style_anchor != ""
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_template_tools.py -v
```

- [ ] **Step 3: 创建 backend/tools/template_tools.py**

```python
"""docx 模板解析工具。

从 Word 文档提取章节树、样式锚点、占位符，输出 TemplateSchema。
固定块判断：段落文字不包含 {{}} 且标题 is_fixed=False（默认需要生成）。
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Optional

from docx import Document
from docx.oxml.ns import qn

from backend.models.template import TemplateSchema, TemplateSection

_PLACEHOLDER_RE = re.compile(r"\{\{[^}]+\}\}")
_HEADING_STYLE_MAP = {
    "heading 1": 1, "heading 2": 2, "heading 3": 3,
    "标题 1": 1, "标题 2": 2, "标题 3": 3,
    "标题1": 1, "标题2": 2, "标题3": 3,
}


def _style_level(style_name: str) -> Optional[int]:
    return _HEADING_STYLE_MAP.get(style_name.lower())


def parse_docx_template(file_path: str) -> TemplateSchema:
    """解析 docx 模板，返回 TemplateSchema。"""
    doc = Document(file_path)
    template_id = str(uuid.uuid4())

    sections: list[TemplateSection] = []
    stack: list[TemplateSection] = []  # 父节点栈
    placeholders: set[str] = set()
    global_styles: dict = {}

    # 提取全局样式
    if doc.styles:
        try:
            normal = doc.styles["Normal"]
            if normal.font and normal.font.name:
                global_styles["font_family"] = normal.font.name
            if normal.font and normal.font.size:
                global_styles["font_size"] = int(normal.font.size.pt)
        except Exception:
            pass

    for para in doc.paragraphs:
        text = para.text.strip()
        style_name = para.style.name if para.style else "Normal"
        level = _style_level(style_name)

        # 提取占位符
        found = _PLACEHOLDER_RE.findall(para.text)
        placeholders.update(found)

        if level is not None and text:
            # 这是一个标题段落
            section = TemplateSection(
                section_id=str(uuid.uuid4()),
                title=text,
                level=level,
                content_hint="",
                is_fixed=False,
                has_table=False,
                table_headers=[],
                style_anchor=style_name,
            )
            # 维护父子关系
            while stack and stack[-1].level >= level:
                stack.pop()
            if stack:
                section.parent_id = stack[-1].section_id
                stack[-1].children.append(section)
            else:
                sections.append(section)
            stack.append(section)
        elif stack and text:
            # 普通段落：更新最近一个 heading 的 content_hint
            if not stack[-1].content_hint:
                stack[-1].content_hint = text[:200]

    # 检测表格
    for table in doc.tables:
        # 找到表格前的最近一个章节
        if stack and table.rows:
            headers = [cell.text.strip() for cell in table.rows[0].cells]
            stack[-1].has_table = True
            if not stack[-1].table_headers:
                stack[-1].table_headers = headers

    return TemplateSchema(
        template_id=template_id,
        file_path=str(file_path),
        doc_type="bid_doc",
        sections=sections,
        global_styles=global_styles,
        placeholders=sorted(placeholders),
    )


def extract_placeholders(file_path: str) -> list[str]:
    """快速提取 docx 中的所有 {{占位符}}。"""
    doc = Document(file_path)
    placeholders: set[str] = set()
    for para in doc.paragraphs:
        placeholders.update(_PLACEHOLDER_RE.findall(para.text))
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                placeholders.update(_PLACEHOLDER_RE.findall(cell.text))
    return sorted(placeholders)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_template_tools.py -v
```

- [ ] **Step 5: Commit**

```bash
git add backend/tools/template_tools.py tests/unit/test_template_tools.py
git commit -m "feat: docx template parser extracting section tree and placeholders"
```

### Task 7: 文件输出工具（docx 组装与报告生成）

**Files:**
- Create: `backend/tools/file_output.py`
- Create: `tests/unit/test_file_output.py`

- [ ] **Step 1: 写失败测试**

创建 `tests/unit/test_file_output.py`：
```python
"""文件输出工具测试。"""

import json
from pathlib import Path

from docx import Document

from backend.models.generation import DraftSection
from backend.models.rag import EvidenceChunk
from backend.tools.file_output import (
    assemble_docx,
    write_generation_report,
    write_unresolved_items,
)


def _make_drafts() -> list[DraftSection]:
    return [
        DraftSection(
            section_id="s1", title="第一章 项目概述",
            content="本项目旨在建设智慧园区平台。", token_usage=100, status="draft",
        ),
        DraftSection(
            section_id="s2", title="第二章 技术方案",
            content="采用微服务架构，[待确认]具体技术选型。",
            unresolved_items=["具体技术选型"],
            token_usage=200, status="draft",
        ),
        DraftSection(
            section_id="s3", title="第三章 失败章节",
            content="", status="failed", error_message="LLM 调用超时",
        ),
    ]


def test_assemble_docx_creates_file(tmp_path):
    drafts = _make_drafts()
    output_path = tmp_path / "output.docx"
    assemble_docx(drafts, output_path=output_path)
    assert output_path.exists()
    doc = Document(str(output_path))
    full_text = " ".join(p.text for p in doc.paragraphs)
    assert "项目概述" in full_text
    assert "技术方案" in full_text


def test_assemble_docx_failed_section_placeholder(tmp_path):
    drafts = _make_drafts()
    output_path = tmp_path / "output.docx"
    assemble_docx(drafts, output_path=output_path)
    doc = Document(str(output_path))
    full_text = " ".join(p.text for p in doc.paragraphs)
    assert "本章节生成失败" in full_text


def test_write_generation_report(tmp_path):
    drafts = _make_drafts()
    report_path = tmp_path / "generation_report.json"
    write_generation_report(drafts, report_path)
    assert report_path.exists()
    data = json.loads(report_path.read_text(encoding="utf-8"))
    assert data["total_sections"] == 3
    assert data["failed_sections"] == ["s3"]


def test_write_unresolved_items(tmp_path):
    drafts = _make_drafts()
    path = tmp_path / "unresolved_items.json"
    write_unresolved_items(drafts, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["items"]) > 0
    assert any(item["section_id"] == "s2" for item in data["items"])
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_file_output.py -v
```

- [ ] **Step 3: 创建 backend/tools/file_output.py**

```python
"""文件输出工具：组装 docx、生成 JSON 报告。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt

from backend.models.generation import DraftSection

_FAILED_PLACEHOLDER = "[本章节生成失败，请人工补写]"


def assemble_docx(
    draft_sections: list[DraftSection],
    output_path: Path,
    template_path: Path | None = None,
) -> None:
    """将 DraftSection 列表组装成 docx 文档。

    若提供 template_path，基于模板创建以保留样式；否则创建新文档。
    """
    if template_path and Path(template_path).exists():
        doc = Document(str(template_path))
        # 清空模板正文（保留样式）
        for el in list(doc.element.body):
            doc.element.body.remove(el)
    else:
        doc = Document()

    for section in draft_sections:
        # 写标题
        level = _infer_heading_level(section.title)
        doc.add_heading(section.title, level=level)

        # 写正文
        if section.status == "failed":
            p = doc.add_paragraph(_FAILED_PLACEHOLDER)
            p.runs[0].bold = True
        elif section.content:
            for line in section.content.split("\n"):
                if line.strip():
                    doc.add_paragraph(line)

    doc.save(str(output_path))


def _infer_heading_level(title: str) -> int:
    """从标题文字推断层级（简单规则）。"""
    import re
    if re.match(r"^第[一二三四五六七八九十百\d]+章", title):
        return 1
    if re.match(r"^\d+\.\d+\s", title):
        return 2
    if re.match(r"^\d+\.\d+\.\d+\s", title):
        return 3
    return 1


def write_generation_report(
    draft_sections: list[DraftSection], output_path: Path
) -> None:
    """输出 generation_report.json。"""
    failed = [s.section_id for s in draft_sections if s.status == "failed"]
    unresolved_count = sum(len(s.unresolved_items) for s in draft_sections)
    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "total_sections": len(draft_sections),
        "completed_sections": len([s for s in draft_sections if s.status != "failed"]),
        "failed_sections": failed,
        "total_unresolved_items": unresolved_count,
        "total_tokens_used": sum(s.token_usage for s in draft_sections),
        "sections": [
            {
                "section_id": s.section_id,
                "title": s.title,
                "status": s.status,
                "token_usage": s.token_usage,
                "unresolved_count": len(s.unresolved_items),
                "error_message": s.error_message,
            }
            for s in draft_sections
        ],
    }
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def write_unresolved_items(
    draft_sections: list[DraftSection], output_path: Path
) -> None:
    """输出 unresolved_items.json，列出所有需要人工确认的项。"""
    items = []
    for section in draft_sections:
        for item in section.unresolved_items:
            items.append({
                "section_id": section.section_id,
                "section_title": section.title,
                "item": item,
            })
    data = {
        "generated_at": datetime.utcnow().isoformat(),
        "total_count": len(items),
        "items": items,
    }
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_file_output.py -v
```

- [ ] **Step 5: Commit**

```bash
git add backend/tools/file_output.py tests/unit/test_file_output.py
git commit -m "feat: file output tools for docx assembly and generation reports"
```

---

## Chunk 7: Workflow A（generate_bid_doc）

### Task 8: Prompts 文件

**Files:**
- Create: `config/prompts/__init__.py`（空）
- Create: `config/prompts/generation/section_draft.md`
- Create: `config/prompts/generation/section_rewrite.md`

- [ ] **Step 1: 创建 config/prompts/generation/section_draft.md**

````markdown
你是一名专业的竞标文件撰写专家。请根据以下信息，为竞标文件撰写"{{ section_title }}"章节的内容。

## 项目基本信息
- 项目名称：{{ project_name }}
- 投标单位：{{ bidder_name }}
- 招标单位：{{ tender_org }}
- 项目类型：{{ project_type }}

## 本章写作指引
{{ writing_instruction }}

## 必须覆盖的要点
{% for point in key_points %}
- {{ point }}
{% endfor %}

## 参考资料（来自知识库）
{% for chunk in evidence_chunks %}
【来源：{{ chunk.source_file }}】
{{ chunk.content }}

{% endfor %}

## 写作要求
1. 内容必须基于"参考资料"中的证据。若证据不足，请在对应位置标注 [待确认：具体说明缺少什么信息]
2. 不得编造具体数字、资质证书、成功案例、人员姓名等高风险信息
3. 字数控制在 {{ word_limit }} 字以内（0表示不限制）
4. 使用正式的竞标文件语言风格
5. 直接输出章节正文，不要包含"章节标题"本身

请开始撰写：
````

- [ ] **Step 2: 创建 config/prompts/generation/section_rewrite.md**

````markdown
你是一名专业的竞标文件修改专家。请根据以下校核意见，对"{{ section_title }}"章节进行修改。

## 原始内容
{{ original_content }}

## 需要修改的问题
{% for issue in issues %}
- [{{ issue.severity }}] {{ issue.description }}
  建议：{{ issue.suggestion }}
{% endfor %}

## 参考资料（来自知识库）
{% for chunk in evidence_chunks %}
【来源：{{ chunk.source_file }}】
{{ chunk.content }}

{% endfor %}

## 修改要求
1. 针对每个问题进行修改，保留原文的正确部分
2. 若参考资料中没有足够依据，标注 [待确认：缺少XXX信息]
3. 不得编造具体数字、资质、案例等高风险信息
4. 输出完整修改后的章节正文，不包含标题

请输出修改后的内容：
````

### Task 9: LangGraph Workflow A 实现

**Files:**
- Create: `backend/agents/__init__.py`
- Create: `backend/agents/template_agent.py`
- Create: `backend/agents/generation_agent.py`
- Create: `backend/workflows/__init__.py`
- Create: `backend/workflows/generate_bid_doc.py`
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/test_generate_workflow.py`

- [ ] **Step 1: 写集成测试（mock LLM）**

创建 `tests/integration/test_generate_workflow.py`：
```python
"""Workflow A 集成测试（使用 mock LLM，无需真实 API）。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from docx import Document

from backend.models.project import ProjectProfile, OutlineItem
from backend.workflows.generate_bid_doc import build_generate_workflow, run_generate_workflow


@pytest.fixture
def project_profile():
    return ProjectProfile(
        project_id="test_proj",
        project_name="智慧园区系统",
        bidder_name="科技公司",
        tender_org="某市政府",
        project_type="服务类",
    )


@pytest.fixture
def outline():
    return [
        OutlineItem(
            item_id="1", title="第一章 项目概述", level=1,
            writing_instruction="描述项目背景和目标",
            key_points=["项目背景", "建设目标"],
        ),
        OutlineItem(
            item_id="2", title="第二章 技术方案", level=1,
            writing_instruction="描述技术架构",
            key_points=["技术路线", "系统架构"],
        ),
    ]


@pytest.fixture
def sample_template(tmp_path):
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("{{项目名称}}相关内容。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("技术说明。")
    path = tmp_path / "template.docx"
    doc.save(str(path))
    return path


@pytest.fixture
def sample_knowledge(tmp_path):
    k_dir = tmp_path / "knowledge"
    k_dir.mkdir()
    (k_dir / "company.txt").write_text("公司具有15年软件开发经验，ISO 9001认证。", encoding="utf-8")
    return k_dir


@pytest.mark.asyncio
async def test_generate_workflow_runs_end_to_end(
    tmp_path, project_profile, outline, sample_template, sample_knowledge
):
    """端到端测试：mock LLM，验证工作流能跑通并生成文件。"""
    workspace = tmp_path / "workspace" / "test_proj"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = AsyncMock()
    mock_llm.chat = AsyncMock(return_value="这是生成的章节内容，基于公司的实际能力。")

    mock_embedder = MagicMock()
    import numpy as np
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    result = await run_generate_workflow(
        task_id="test_task_001",
        project_profile=project_profile,
        outline=outline,
        template_path=sample_template,
        knowledge_dir=sample_knowledge,
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
        reranker=None,
    )

    assert result["status"] == "completed"
    output_docx = workspace / "outputs" / "bid_document.docx"
    assert output_docx.exists()
    gen_report = workspace / "outputs" / "generation_report.json"
    assert gen_report.exists()
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/integration/test_generate_workflow.py -v
```

- [ ] **Step 3: 创建 backend/agents/template_agent.py**

```python
"""LangGraph 节点：模板解析与大纲加载。"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from backend.models.project import OutlineItem
from backend.models.workflow import GenerateBidDocState
from backend.tools.template_tools import parse_docx_template

logger = logging.getLogger(__name__)


async def parse_template_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点1：解析 docx 模板，生成 TemplateSchema。"""
    if state.get("cancel_requested"):
        return {**state, "status": "cancelled"}

    template_path = state["template_path"]  # 由调用方注入
    logger.info("解析模板: %s", template_path)
    schema = parse_docx_template(str(template_path))
    logs = list(state.get("logs", []))
    logs.append(f"模板解析完成，发现 {len(schema.sections)} 个章节")
    return {**state, "template_schema": schema, "progress": 10, "logs": logs}


async def load_outline_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点2：从 outline.json 加载大纲并与模板对齐。"""
    if state.get("cancel_requested"):
        return {**state, "status": "cancelled"}

    outline_path = state["outline_path"]  # 由调用方注入
    logger.info("加载大纲: %s", outline_path)
    raw = json.loads(Path(outline_path).read_text(encoding="utf-8"))
    # 支持两种格式：list[dict] 或 {"items": [...]}
    if isinstance(raw, list):
        items = raw
    else:
        items = raw.get("items", raw)
    outline = [OutlineItem(**item) for item in items]
    logs = list(state.get("logs", []))
    logs.append(f"大纲加载完成，共 {len(outline)} 个顶层章节")
    return {**state, "outline": outline, "progress": 20, "logs": logs}
```

- [ ] **Step 4: 创建 backend/agents/generation_agent.py**

```python
"""LangGraph 节点：RAG 构建与章节生成。"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from jinja2 import Template

from backend.models.generation import DraftSection
from backend.models.workflow import GenerateBidDocState
from backend.tools.rag_tools import RAGStore, ingest_directory

logger = logging.getLogger(__name__)

_UNRESOLVED_RE = re.compile(r"\[待确认[：:][^\]]*\]")

_SECTION_DRAFT_PROMPT_PATH = Path("config/prompts/generation/section_draft.md")


def _load_prompt(path: Path) -> Template:
    return Template(path.read_text(encoding="utf-8"))


async def build_rag_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点3：构建或复用知识库索引。"""
    if state.get("cancel_requested"):
        return {**state, "status": "cancelled"}

    workspace = Path(state["workspace"])
    knowledge_dir = Path(state["knowledge_dir"])
    embedder = state["embedder"]
    reranker = state.get("reranker")

    store = RAGStore(
        index_dir=workspace / "vector_store",
        embedder=embedder,
        reranker=reranker,
    )
    logs = list(state.get("logs", []))

    if store.is_built():
        store.load()
        logs.append("复用已有知识库索引")
    else:
        count = ingest_directory(knowledge_dir, store)
        logs.append(f"知识库构建完成，共 {count} 个 chunk")

    return {**state, "rag_store": store, "progress": 30, "logs": logs}


async def generate_sections_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点4：串行生成所有章节草稿。"""
    outline = state["outline"] or []
    rag_store: RAGStore = state["rag_store"]
    llm = state["llm_client"]
    profile = state["project_profile"]
    workspace = Path(state["workspace"])
    settings_obj = state.get("settings")

    prompt_template = _load_prompt(_SECTION_DRAFT_PROMPT_PATH)
    draft_sections: list[DraftSection] = []
    all_unresolved: list[str] = []
    total = len(outline)

    for i, item in enumerate(outline):
        if state.get("cancel_requested"):
            break

        logger.info("生成章节 [%d/%d]: %s", i + 1, total, item.title)
        evidence = rag_store.retrieve(
            query=f"{item.title} {' '.join(item.key_points)}",
            top_k=8,
            rerank_top_n=4,
        )

        prompt = prompt_template.render(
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
            status = "draft"
            error_msg = None
        except Exception as e:
            logger.error("章节生成失败: %s, 错误: %s", item.title, e)
            content = ""
            unresolved = []
            status = "failed"
            error_msg = str(e)

        draft = DraftSection(
            section_id=item.item_id,
            title=item.title,
            content=content,
            evidence_refs=evidence,
            unresolved_items=unresolved,
            token_usage=len(content),  # 简单估算
            status=status,
            error_message=error_msg,
        )
        # 保存单章草稿
        draft_path = workspace / "drafts" / f"section_{item.item_id}.json"
        draft_path.write_text(draft.model_dump_json(indent=2), encoding="utf-8")

        draft_sections.append(draft)
        all_unresolved.extend(unresolved)

    progress = 30 + int(60 * (i + 1) / max(total, 1))
    logs = list(state.get("logs", []))
    logs.append(f"章节生成完成：{len(draft_sections)}/{total}，待确认项 {len(all_unresolved)} 个")

    return {
        **state,
        "draft_sections": draft_sections,
        "unresolved_items": all_unresolved,
        "progress": progress,
        "logs": logs,
    }


async def assemble_doc_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点5：将草稿组装为 docx 文档。"""
    if state.get("cancel_requested"):
        return {**state, "status": "cancelled"}

    from backend.tools.file_output import assemble_docx

    workspace = Path(state["workspace"])
    template_path = state.get("template_path")
    output_path = workspace / "outputs" / "bid_document.docx"

    assemble_docx(
        draft_sections=state["draft_sections"],
        output_path=output_path,
        template_path=Path(template_path) if template_path else None,
    )
    logs = list(state.get("logs", []))
    logs.append(f"文档已生成：{output_path}")
    return {
        **state,
        "output_docx_path": str(output_path),
        "progress": 90,
        "logs": logs,
    }


async def write_reports_node(state: GenerateBidDocState) -> GenerateBidDocState:
    """节点6：输出 generation_report.json 和 unresolved_items.json。"""
    from backend.tools.file_output import write_generation_report, write_unresolved_items

    workspace = Path(state["workspace"])
    drafts = state["draft_sections"]

    report_path = workspace / "outputs" / "generation_report.json"
    unresolved_path = workspace / "outputs" / "unresolved_items.json"
    write_generation_report(drafts, report_path)
    write_unresolved_items(drafts, unresolved_path)

    logs = list(state.get("logs", []))
    logs.append("报告已生成")
    return {
        **state,
        "generation_report": {"report_path": str(report_path)},
        "status": "completed",
        "progress": 100,
        "logs": logs,
    }
```

- [ ] **Step 5: 创建 backend/workflows/generate_bid_doc.py**

```python
"""Workflow A：generate_bid_doc LangGraph StateGraph 定义。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from backend.agents.generation_agent import (
    assemble_doc_node,
    build_rag_node,
    generate_sections_node,
    write_reports_node,
)
from backend.agents.template_agent import load_outline_node, parse_template_node
from backend.models.project import OutlineItem, ProjectProfile
from backend.models.workflow import GenerateBidDocState

logger = logging.getLogger(__name__)


def build_generate_workflow() -> Any:
    """构建 LangGraph generate_bid_doc 工作流图。"""
    graph = StateGraph(GenerateBidDocState)

    graph.add_node("parse_template", parse_template_node)
    graph.add_node("load_outline", load_outline_node)
    graph.add_node("build_rag", build_rag_node)
    graph.add_node("generate_sections", generate_sections_node)
    graph.add_node("assemble_doc", assemble_doc_node)
    graph.add_node("write_reports", write_reports_node)

    graph.set_entry_point("parse_template")
    graph.add_edge("parse_template", "load_outline")
    graph.add_edge("load_outline", "build_rag")
    graph.add_edge("build_rag", "generate_sections")
    graph.add_edge("generate_sections", "assemble_doc")
    graph.add_edge("assemble_doc", "write_reports")
    graph.add_edge("write_reports", END)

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
    app = build_generate_workflow()

    initial_state: GenerateBidDocState = {
        "task_id": task_id,
        "project_id": project_profile.project_id,
        "project_profile": project_profile,
        "status": "running",
        "error": None,
        "progress": 0,
        "logs": [],
        "cancel_requested": False,
        "template_path": str(template_path),
        "outline_path": str(workspace / "inputs" / "outline.json"),
        "outline": outline,
        "knowledge_dir": str(knowledge_dir),
        "workspace": str(workspace),
        "llm_client": llm_client,
        "embedder": embedder,
        "reranker": reranker,
        "template_schema": None,
        "draft_sections": [],
        "unresolved_items": [],
        "output_docx_path": None,
        "generation_report": None,
        "rag_store": None,
    }

    try:
        final_state = await app.ainvoke(initial_state)
        return final_state
    except Exception as e:
        logger.error("Workflow A 失败: %s", e, exc_info=True)
        return {**initial_state, "status": "failed", "error": str(e)}
```

- [ ] **Step 6: 运行集成测试**

```bash
pytest tests/integration/test_generate_workflow.py -v
```

预期：PASS

- [ ] **Step 7: Commit**

```bash
git add backend/agents/ backend/workflows/ config/prompts/ tests/integration/
git commit -m "feat: Workflow A generate_bid_doc with LangGraph StateGraph"
```

---

## Chunk 8: FastAPI 服务层

### Task 10: FastAPI 主应用与路由

**Files:**
- Create: `backend/main.py`
- Create: `backend/api/__init__.py`
- Create: `backend/api/deps.py`
- Create: `backend/api/v1/__init__.py`
- Create: `backend/api/v1/projects.py`
- Create: `backend/api/v1/files.py`
- Create: `backend/api/v1/rag.py`
- Create: `backend/api/v1/tasks.py`
- Create: `backend/api/v1/ws.py`
- Create: `tests/integration/test_api.py`

- [ ] **Step 1: 写 API 集成测试（使用 TestClient）**

创建 `tests/integration/test_api.py`：
```python
"""FastAPI API 集成测试。"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.db.orm_models import Base
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    app = create_app(db_url="sqlite:///:memory:", workspace_dir=str(tmp_path))
    # 初始化内存 DB
    from backend.db.database import init_db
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
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/integration/test_api.py -v
```

- [ ] **Step 3: 创建 backend/api/deps.py**

```python
"""FastAPI 依赖注入。"""

from __future__ import annotations

from typing import Generator

from sqlalchemy.orm import Session

from backend.db.database import SessionLocal
from config.settings import settings as _settings


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_settings():
    return _settings
```

- [ ] **Step 4: 创建 backend/api/v1/projects.py**

```python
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
```

- [ ] **Step 5: 创建 backend/api/v1/files.py**

```python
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
```

- [ ] **Step 6: 创建 backend/api/v1/rag.py**

```python
"""知识库管理 API。"""

from __future__ import annotations

import asyncio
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
```

- [ ] **Step 7: 创建 backend/api/v1/tasks.py**

```python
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


async def _run_generate(task_id: str, project_id: str, req: GenerateRequest, settings, db_url: str):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session as S
    from backend.db.database import SessionLocal
    from backend.tools.llm_client import build_embedder, build_llm_client
    from backend.workflows.generate_bid_doc import run_generate_workflow
    import json

    with SessionLocal() as db:
        record = crud.get_project(db, project_id)
        profile = ProjectProfile(**record.data)
        workspace = settings.workspace_for(project_id)
        outline_path = workspace / "inputs" / req.outline_file
        outline_raw = json.loads(outline_path.read_text(encoding="utf-8"))
        items = outline_raw if isinstance(outline_raw, list) else outline_raw.get("items", [])
        outline = [OutlineItem(**i) for i in items]

        crud.update_task_status(db, task_id, status="running", progress=5, current_step="初始化")

    llm = build_llm_client(settings)
    embedder = build_embedder(settings)

    with SessionLocal() as db:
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
    background_tasks.add_task(_run_generate, task_id, project_id, req, settings, settings.database_url)
    return {"success": True, "data": {"task_id": task_id}, "message": "任务已启动"}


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


@router.get("/list/{project_id}")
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
```

- [ ] **Step 8: 创建 backend/api/v1/ws.py**

```python
"""WebSocket 任务进度推送。"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.db.database import SessionLocal
from backend.db import crud

router = APIRouter(prefix="/ws", tags=["websocket"])


@router.websocket("/tasks/{task_id}")
async def task_progress_ws(websocket: WebSocket, task_id: str):
    """订阅任务实时进度，每秒推送一次状态，任务完成或断开时关闭。"""
    await websocket.accept()
    try:
        last_progress = -1
        while True:
            with SessionLocal() as db:
                record = crud.get_task(db, task_id)

            if record is None:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "task_id": task_id,
                    "progress": None,
                    "message": "任务不存在",
                    "timestamp": datetime.utcnow().isoformat(),
                }))
                break

            if record.progress != last_progress:
                last_progress = record.progress
                await websocket.send_text(json.dumps({
                    "type": "progress",
                    "task_id": task_id,
                    "progress": record.progress,
                    "message": record.current_step,
                    "timestamp": datetime.utcnow().isoformat(),
                }))

            if record.status in ("completed", "failed", "cancelled"):
                await websocket.send_text(json.dumps({
                    "type": "done",
                    "task_id": task_id,
                    "progress": record.progress,
                    "message": f"任务{record.status}：{record.current_step}",
                    "timestamp": datetime.utcnow().isoformat(),
                }))
                break

            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
```

- [ ] **Step 9: 创建 backend/main.py**

```python
"""FastAPI 应用主入口。"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1 import projects, files, rag, tasks, ws
from backend.db.database import init_db
from config.settings import settings


def create_app(db_url: str | None = None, workspace_dir: str | None = None) -> FastAPI:
    """工厂函数，便于测试时注入配置。"""
    app = FastAPI(
        title="辅助竞标 Agent 系统",
        version="0.1.0",
        description="竞标文件生产与校核 Agent MVP",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    async def startup():
        init_db()

    @app.get("/health")
    def health():
        return {"success": True, "message": "ok"}

    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(files.router, prefix="/api/v1")
    app.include_router(rag.router, prefix="/api/v1")
    app.include_router(tasks.router, prefix="/api/v1")
    app.include_router(ws.router, prefix="/api/v1")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
```

- [ ] **Step 10: 运行 API 测试**

```bash
pytest tests/integration/test_api.py -v
```

预期：所有测试 PASS

- [ ] **Step 11: 手动启动服务验证**

```bash
cd D:\project\writing_agent
python -m backend.main
```

访问 `http://localhost:8000/docs` 确认 Swagger UI 正常显示。

- [ ] **Step 12: Commit**

```bash
git add backend/main.py backend/api/ tests/integration/test_api.py
git commit -m "feat: FastAPI service with projects, files, rag, tasks, websocket routes"
```

---

## Chunk 9: 汇总测试与 README

### Task 11: 运行全量测试并写 README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 运行全量测试，确认无失败**

```bash
pytest tests/ -v --cov=backend --cov=config --cov-report=term-missing
```

预期：所有测试 PASS，覆盖率 > 70%

- [ ] **Step 2: 写 README.md**

```markdown
# 辅助竞标 Agent 系统 MVP

面向竞标文件生产与校核的 Agent 系统，Phase 1 实现了文档生成工作流核心骨架。

## 快速开始

### 1. 安装依赖

\```bash
pip install -e ".[dev]"
\```

### 2. 配置环境

\```bash
cp .env.example .env
# 编辑 .env，设置 LLM_BASE_URL 等配置
\```

### 3. 启动服务

\```bash
python -m backend.main
\```

访问 http://localhost:8000/docs 查看 API 文档。

## 典型工作流（A：生成竞标文档）

1. **创建项目**：`POST /api/v1/projects`
2. **上传文件**：`POST /api/v1/files/upload/{project_id}`
   - template_docx：竞标模板
   - outline：大纲 JSON
   - knowledge：知识库文档（可多个）
3. **构建知识库**：`POST /api/v1/rag/ingest/{project_id}`
4. **触发生成**：`POST /api/v1/tasks/generate/{project_id}`
5. **查看进度**：`GET /api/v1/tasks/{task_id}` 或 WS `/api/v1/ws/tasks/{task_id}`
6. **下载结果**：`GET /api/v1/files/download/{project_id}/bid_document.docx`

## 支持的 LLM 后端

通过 `.env` 配置 `LLM_BASE_URL` 切换：

| 后端 | BASE_URL |
|------|---------|
| Ollama | http://localhost:11434/v1 |
| vLLM | http://localhost:8000/v1 |
| SGLang | http://localhost:30000/v1 |
| DeepSeek | https://api.deepseek.com |

## 运行测试

\```bash
pytest tests/ -v
\```
```

- [ ] **Step 3: 保存内存（跨会话关键信息）**

将项目关键路径写入内存文件，便于后续 Phase 2/3 继续。

- [ ] **Step 4: 最终 Commit**

```bash
git add README.md
git commit -m "docs: README with quickstart and workflow guide"
git tag v0.1.0-phase1
```

---

## 执行检查清单

Phase 1 完成验证：

- [ ] `pytest tests/ -v` 全绿
- [ ] `python -m backend.main` 启动成功
- [ ] `http://localhost:8000/docs` Swagger UI 正常
- [ ] 上传示例文件后能触发 generate 任务并在 outputs/ 找到 bid_document.docx
- [ ] generation_report.json 和 unresolved_items.json 正常生成

---

## CORRECTIONS（Plan Review v2 修正）

> **工程师须知：** 以下修正覆盖正文中对应代码片段，实现时以本节为准。

---

### C1 + C2：WorkflowState TypedDict 与 LangGraph 节点依赖注入（替换 Task 2 Step 10 + Task 9 全部代码）

**问题：** `total=False` 使所有字段变为可选；运行时依赖（llm_client、embedder 等）注入到 state 中会被 LangGraph 在节点间丢弃。

**修正：`backend/models/workflow.py`（替换原 Step 10）**

```python
"""LangGraph 工作流状态类型定义。"""

from __future__ import annotations

from typing import Optional, TypedDict

from backend.models.generation import DraftSection
from backend.models.project import OutlineItem, ProjectProfile
from backend.models.ppt import SlideSpec
from backend.models.review import ReviewReport
from backend.models.template import TemplateSchema


class BaseWorkflowState(TypedDict):
    """所有工作流共享的基础状态字段（total=True，必填字段用 Optional 标注可空）。"""

    task_id: str
    project_id: str
    project_profile: ProjectProfile
    status: str
    error: Optional[str]
    progress: int
    logs: list[str]
    cancel_requested: bool


class GenerateBidDocState(BaseWorkflowState):
    """Workflow A：generate_bid_doc 状态。只存纯数据，运行时依赖通过闭包注入。"""

    template_schema: Optional[TemplateSchema]
    outline: Optional[list[OutlineItem]]
    draft_sections: list[DraftSection]
    unresolved_items: list[str]
    output_docx_path: Optional[str]
    generation_report: Optional[dict]


class ReviewBidDocState(BaseWorkflowState):
    bid_file_path: str
    review_rules: Optional[str]
    all_issues: list
    review_report: Optional[ReviewReport]
    output_report_json: Optional[str]
    output_report_md: Optional[str]


class BidToPptState(BaseWorkflowState):
    bid_file_path: str
    ppt_template_path: str
    page_limit: int
    slide_specs: list[SlideSpec]
    output_pptx_path: Optional[str]
    ppt_outline: Optional[dict]
```

**修正：`backend/agents/generation_agent.py`（替换原 Task 9 Step 4）**

使用闭包注入运行时依赖，节点函数不从 state 读取 llm/embedder：

```python
"""LangGraph 节点：RAG 构建与章节生成（闭包工厂版）。"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Optional

from jinja2 import Template

from backend.models.generation import DraftSection
from backend.models.workflow import GenerateBidDocState
from backend.tools.rag_tools import RAGStore, ingest_directory

logger = logging.getLogger(__name__)
_UNRESOLVED_RE = re.compile(r"\[待确认[：:][^\]]*\]")
_SECTION_DRAFT_PROMPT_PATH = Path("config/prompts/generation/section_draft.md")


def _load_prompt(path: Path) -> Template:
    return Template(path.read_text(encoding="utf-8"))


def make_build_rag_node(embedder: Any, reranker: Optional[Any], workspace: Path, knowledge_dir: Path):
    """工厂：返回捕获运行时依赖的 build_rag 节点函数。"""

    async def build_rag_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        store = RAGStore(index_dir=workspace / "vector_store", embedder=embedder, reranker=reranker)
        logs = list(state.get("logs", []))
        if store.is_built():
            store.load()
            logs.append("复用已有知识库索引")
        else:
            count = ingest_directory(knowledge_dir, store)
            logs.append(f"知识库构建完成，共 {count} 个 chunk")
        # 将 store 存入临时容器（通过闭包传给后续节点）
        embedder._rag_store = store  # 借用 embedder 命名空间传递（见 make_generate_sections_node）
        return {"progress": 30, "logs": logs}

    return build_rag_node


def make_generate_sections_node(llm: Any, embedder: Any, workspace: Path):
    """工厂：返回捕获 llm/embedder/workspace 的章节生成节点函数。"""

    async def generate_sections_node(state: GenerateBidDocState) -> dict:
        outline = state.get("outline") or []
        rag_store: RAGStore = getattr(embedder, "_rag_store", None)
        profile = state["project_profile"]
        prompt_template = _load_prompt(_SECTION_DRAFT_PROMPT_PATH)
        draft_sections: list[DraftSection] = []
        all_unresolved: list[str] = []
        total = len(outline)

        for i, item in enumerate(outline):
            if state.get("cancel_requested"):
                break
            evidence = rag_store.retrieve(
                query=f"{item.title} {' '.join(item.key_points)}", top_k=8, rerank_top_n=4
            ) if rag_store else []

            prompt = prompt_template.render(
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
                status = "draft"
                error_msg = None
            except Exception as e:
                logger.error("章节生成失败: %s，错误: %s", item.title, e)
                content, unresolved, status, error_msg = "", [], "failed", str(e)

            draft = DraftSection(
                section_id=item.item_id, title=item.title, content=content,
                evidence_refs=evidence, unresolved_items=unresolved,
                token_usage=len(content), status=status, error_message=error_msg,
            )
            draft_path = workspace / "drafts" / f"section_{item.item_id}.json"
            draft_path.write_text(draft.model_dump_json(indent=2), encoding="utf-8")
            draft_sections.append(draft)
            all_unresolved.extend(unresolved)

        progress = 30 + int(60 * (i + 1) / max(total, 1)) if total else 90
        logs = list(state.get("logs", []))
        logs.append(f"章节生成完成：{len(draft_sections)}/{total}，待确认项 {len(all_unresolved)} 个")
        return {"draft_sections": draft_sections, "unresolved_items": all_unresolved,
                "progress": progress, "logs": logs}

    return generate_sections_node
```

**修正：`backend/agents/template_agent.py`（替换原 Task 9 Step 3）**

```python
"""LangGraph 节点：模板解析与大纲加载（闭包工厂版）。"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from backend.models.project import OutlineItem
from backend.models.workflow import GenerateBidDocState
from backend.tools.template_tools import parse_docx_template

logger = logging.getLogger(__name__)


def make_parse_template_node(template_path: Path):
    async def parse_template_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        schema = parse_docx_template(str(template_path))
        logs = list(state.get("logs", []))
        logs.append(f"模板解析完成，发现 {len(schema.sections)} 个章节")
        return {"template_schema": schema, "progress": 10, "logs": logs}
    return parse_template_node


def make_load_outline_node(outline_path: Path):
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
```

**修正：`backend/workflows/generate_bid_doc.py`（替换原 Task 9 Step 5）**

```python
"""Workflow A：generate_bid_doc LangGraph StateGraph（闭包注入版）。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from backend.agents.generation_agent import make_build_rag_node, make_generate_sections_node
from backend.agents.template_agent import make_load_outline_node, make_parse_template_node
from backend.models.project import OutlineItem, ProjectProfile
from backend.models.workflow import GenerateBidDocState

logger = logging.getLogger(__name__)


async def _assemble_doc_node(workspace: Path, template_path: Optional[Path]):
    """返回 assemble_doc 节点（工厂）。"""
    from backend.tools.file_output import assemble_docx

    async def assemble_doc_node(state: GenerateBidDocState) -> dict:
        if state.get("cancel_requested"):
            return {"status": "cancelled"}
        output_path = workspace / "outputs" / "bid_document.docx"
        assemble_docx(state["draft_sections"], output_path=output_path,
                      template_path=template_path if template_path and template_path.exists() else None)
        logs = list(state.get("logs", []))
        logs.append(f"文档已生成：{output_path}")
        return {"output_docx_path": str(output_path), "progress": 90, "logs": logs}

    return assemble_doc_node


async def _write_reports_node(workspace: Path):
    from backend.tools.file_output import write_generation_report, write_unresolved_items

    async def write_reports_node(state: GenerateBidDocState) -> dict:
        write_generation_report(state["draft_sections"], workspace / "outputs" / "generation_report.json")
        write_unresolved_items(state["draft_sections"], workspace / "outputs" / "unresolved_items.json")
        logs = list(state.get("logs", []))
        logs.append("报告已生成")
        return {"generation_report": {"path": str(workspace / "outputs" / "generation_report.json")},
                "status": "completed", "progress": 100, "logs": logs}

    return write_reports_node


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
    """构建并运行 Workflow A，返回最终 state。"""
    outline_path = workspace / "inputs" / "outline.json"

    graph: StateGraph = StateGraph(GenerateBidDocState)
    graph.add_node("parse_template", make_parse_template_node(template_path))
    graph.add_node("load_outline", make_load_outline_node(outline_path))
    graph.add_node("build_rag", make_build_rag_node(embedder, reranker, workspace, knowledge_dir))
    graph.add_node("generate_sections", make_generate_sections_node(llm_client, embedder, workspace))
    graph.add_node("assemble_doc", await _assemble_doc_node(workspace, template_path))
    graph.add_node("write_reports", await _write_reports_node(workspace))

    graph.set_entry_point("parse_template")
    graph.add_edge("parse_template", "load_outline")
    graph.add_edge("load_outline", "build_rag")
    graph.add_edge("build_rag", "generate_sections")
    graph.add_edge("generate_sections", "assemble_doc")
    graph.add_edge("assemble_doc", "write_reports")
    graph.add_edge("write_reports", END)

    app = graph.compile()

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


def build_generate_workflow(
    template_path: Path, knowledge_dir: Path, workspace: Path,
    llm_client: Any, embedder: Any, reranker: Optional[Any] = None
) -> Any:
    """同步版本（供测试使用）。"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(
        _build_graph(template_path, knowledge_dir, workspace, llm_client, embedder, reranker)
    )
```

---

### C3：Task 10 `tasks.py` 路由顺序修正

**问题：** `GET /{task_id}` 遮蔽 `GET /list/{project_id}`。

**修正：** 将 `list_tasks` 路由改为 `/project/{project_id}`（并更新 spec 中的 API 路径）：

```python
# 原路径 /tasks/list/{project_id} → 改为 /tasks/project/{project_id}
@router.get("/project/{project_id}")
def list_tasks(project_id: str, db: Session = Depends(get_db)):
    ...
```

并将 `get_task`、`get_task_logs`、`cancel_task` 路由统一放在 `list_tasks` 之后。

---

### C4：Task 3 补充 Step（在 Step 3 之前插入）

**Task 3 新增 Step 2.5：创建 `backend/db/__init__.py`**

```
空文件。路径：backend/db/__init__.py
```

同理，确认 `backend/api/__init__.py`、`backend/api/v1/__init__.py`、`backend/agents/__init__.py`、`backend/workflows/__init__.py` 均已在各自 Task 中明确创建。

---

### C5：Task 10 API 测试隔离修正

**问题：** `create_app(db_url, workspace_dir)` 参数未被使用，测试不隔离。

**修正：** 使用 FastAPI `dependency_overrides` 注入测试 DB Session：

```python
# tests/integration/test_api.py

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from backend.db.orm_models import Base
from backend.main import create_app
from backend.api.deps import get_db


@pytest.fixture
def client(tmp_path):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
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
```

同时 `create_app()` 不需要 `db_url` 和 `workspace_dir` 参数（删除这两个参数）。

---

### C6：Task 10 `tasks.py` 中 SessionLocal 显式 commit

**问题：** `with SessionLocal() as db:` 缺少 `db.commit()`，任务状态更新不持久化。

**修正：** 在 `_run_generate` 函数中，每次 `crud.update_task_status(...)` 调用之后，确保 Session 已 commit（crud 函数内部已调用 `db.commit()`，所以核心问题是函数最后的 `with SessionLocal() as db:` 块需要使用同一个 session 或分开成独立 with 块）。推荐方案——去掉 `with` 语法，改为显式：

```python
async def _run_generate(task_id, project_id, req, settings):
    from backend.db.database import SessionLocal
    db = SessionLocal()
    try:
        record = crud.get_project(db, project_id)
        ...
        crud.update_task_status(db, task_id, status="running", ...)
        # crud 内部已 commit，无需额外 commit
    finally:
        db.close()
```

删除 `_run_generate` 中无用的 `db_url: str` 参数。

---

### C7：`main.py` 使用 lifespan 替代 on_event

**修正：** 替换 `@app.on_event("startup")`：

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

def create_app() -> FastAPI:
    app = FastAPI(title="辅助竞标 Agent 系统", version="0.1.0", lifespan=lifespan)
    ...
```

---

### C2b：修复 `generate_bid_doc.py` 中的两个新问题（替换 C2 中的 workflow 代码）

**问题 1：** `_build_graph` 未定义，`build_generate_workflow` 同步包装器有 NameError。
**问题 2：** `embedder._rag_store` 猴子补丁脆弱，改用显式共享 `dict` 容器。

**最终版 `backend/workflows/generate_bid_doc.py`（以此为准，完全替换之前版本）：**

```python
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
```

**同步更新集成测试（完整替换 Task 9 Step 1 写的 `tests/integration/test_generate_workflow.py` 文件，包括 import 行）：**

> **工程师注意：** Task 9 Step 1 中写的测试文件使用了 `build_generate_workflow`，该函数在最终实现中已被 `build_workflow_graph` 替换、`run_generate_workflow` 保留。请用下方代码**整体覆盖** `tests/integration/test_generate_workflow.py`，不要保留旧的 import 行。

```python
# tests/integration/test_generate_workflow.py
"""Workflow A 集成测试（使用 mock LLM，无需真实 API）。"""

import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from docx import Document

from backend.models.project import ProjectProfile, OutlineItem
from backend.workflows.generate_bid_doc import run_generate_workflow  # build_generate_workflow 已移除


@pytest.fixture
def project_profile():
    return ProjectProfile(
        project_id="test_proj", project_name="智慧园区系统",
        bidder_name="科技公司", tender_org="某市政府", project_type="服务类",
    )


@pytest.fixture
def outline():
    return [
        OutlineItem(item_id="1", title="第一章 项目概述", level=1,
                    writing_instruction="描述项目背景和目标", key_points=["项目背景", "建设目标"]),
        OutlineItem(item_id="2", title="第二章 技术方案", level=1,
                    writing_instruction="描述技术架构", key_points=["技术路线", "系统架构"]),
    ]


@pytest.fixture
def sample_template(tmp_path):
    doc = Document()
    doc.add_heading("第一章 项目概述", level=1)
    doc.add_paragraph("{{项目名称}}相关内容。")
    doc.add_heading("第二章 技术方案", level=1)
    doc.add_paragraph("技术说明。")
    path = tmp_path / "template.docx"
    doc.save(str(path))
    return path


@pytest.fixture
def sample_knowledge(tmp_path):
    k_dir = tmp_path / "knowledge"
    k_dir.mkdir()
    (k_dir / "company.txt").write_text("公司具有15年软件开发经验，ISO 9001认证。", encoding="utf-8")
    return k_dir


@pytest.mark.asyncio
async def test_generate_workflow_runs_end_to_end(
    tmp_path, project_profile, outline, sample_template, sample_knowledge
):
    workspace = tmp_path / "workspace" / "test_proj"
    for d in ("inputs", "vector_store", "drafts", "outputs"):
        (workspace / d).mkdir(parents=True)

    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value="这是生成的章节内容。")

    import numpy as np
    mock_embedder = MagicMock()
    mock_embedder.embed = MagicMock(return_value=[np.random.rand(384).tolist()])

    result = await run_generate_workflow(
        task_id="test_task_001",
        project_profile=project_profile,
        outline=outline,
        template_path=sample_template,
        knowledge_dir=sample_knowledge,
        workspace=workspace,
        llm_client=mock_llm,
        embedder=mock_embedder,
        reranker=None,
    )

    assert result["status"] == "completed"
    assert (workspace / "outputs" / "bid_document.docx").exists()
    assert (workspace / "outputs" / "generation_report.json").exists()
```

---

### C9：Prompt 文件 Jinja2 渲染冒烟测试（补充到 Task 8）

**在 Task 8 两个 Step 后补充：**

```python
# tests/unit/test_prompts.py
from pathlib import Path
from jinja2 import Template


def test_section_draft_prompt_renders():
    tmpl = Template(Path("config/prompts/generation/section_draft.md").read_text(encoding="utf-8"))
    result = tmpl.render(
        section_title="技术方案", project_name="测试项目", bidder_name="公司A",
        tender_org="某局", project_type="服务类", writing_instruction="描述架构",
        key_points=["微服务", "云原生"], evidence_chunks=[], word_limit=0,
    )
    assert "技术方案" in result
    assert "公司A" in result


def test_section_rewrite_prompt_renders():
    from backend.models.review import ReviewIssue, IssueSeverity, IssueCategory
    tmpl = Template(Path("config/prompts/generation/section_rewrite.md").read_text(encoding="utf-8"))
    issues = [ReviewIssue(
        issue_id="i1", severity=IssueSeverity.HIGH, category=IssueCategory.COMPLETENESS,
        location="第1章", description="缺少描述", suggestion="补充说明", auto_fixable=False,
    )]
    result = tmpl.render(
        section_title="第一章", original_content="原始内容", issues=issues, evidence_chunks=[]
    )
    assert "第一章" in result
```
