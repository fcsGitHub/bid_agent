# 辅助竞标 Agent 系统 MVP — 设计规格文档

**日期：** 2026-03-11
**状态：** Spec Review v2（已修复所有 critical/major/minor 问题）
**版本：** 1.1

---

## 1. 产品目标

构建一个面向竞标文件生产与校核的 Agent 系统，核心能力：

1. 读取竞标模板，根据大纲和本地 RAG，按模板生成竞标 Word 文件
2. 根据校核规则和本地 RAG，对竞标文件进行结构化校核，输出问题报告
3. 根据竞标文件自动生成汇报 PPT

系统定位：**任务流驱动的文档生产系统**，不是自由聊天机器人。

---

## 2. 技术选型

| 层级 | 技术 | 备注 |
|------|------|------|
| 后端框架 | Python 3.11 + FastAPI | 异步支持，OpenAPI 自动生成 |
| Agent 编排 | LangGraph 0.2.x | StateGraph 定义三条工作流 |
| LLM 调用 | openai SDK（兼容模式） | base_url 可配置，支持 Ollama/vLLM/SGLang/国内 API |
| Embedding | 默认本地 BAAI/bge-m3 | 配置可切换为任意 OpenAI-compatible embedding 接口 |
| 向量库 | FAISS | 本地文件存储，无需额外服务 |
| Reranker | BGE-Reranker（本地） | 可配置为 API reranker |
| Word 处理 | python-docx + docxtpl | 模板解析 + 变量填充 |
| PPT 处理 | python-pptx | 模板布局映射 + 内容填充 |
| 数据模型 | Pydantic v2 | 全流程数据合同 |
| 持久化 | SQLite + SQLAlchemy | 任务状态记录 |
| 文件存储 | 本地文件系统 | workspace/{project_id}/ |
| 前端 | React + Vite + Ant Design | 5 页最小可用界面 |
| 测试 | pytest + pytest-asyncio | 单元 + 集成测试 |

---

## 3. 目录结构

```
writing_agent/
├── pyproject.toml
├── .env.example
├── .gitignore
├── README.md
├── docker-compose.yml
│
├── config/
│   ├── settings.py
│   └── prompts/
│       ├── generation/
│       │   ├── section_draft.md
│       │   └── section_rewrite.md
│       ├── review/
│       │   ├── completeness.md
│       │   ├── consistency.md
│       │   ├── compliance.md
│       │   ├── evidence.md
│       │   ├── format.md
│       │   └── fatal_risk.md
│       └── ppt/
│           └── outline_extract.md
│
├── backend/
│   ├── main.py
│   ├── api/
│   │   ├── deps.py
│   │   └── v1/
│   │       ├── projects.py
│   │       ├── tasks.py
│   │       ├── files.py
│   │       ├── rag.py
│   │       └── ws.py
│   ├── models/
│   │   ├── project.py
│   │   ├── template.py
│   │   ├── rag.py
│   │   ├── generation.py
│   │   ├── review.py
│   │   ├── ppt.py
│   │   └── workflow.py
│   ├── db/
│   │   ├── database.py
│   │   ├── orm_models.py
│   │   └── crud.py
│   ├── workflows/
│   │   ├── generate_bid_doc.py
│   │   ├── review_bid_doc.py
│   │   └── bid_to_ppt.py
│   ├── agents/
│   │   ├── template_agent.py
│   │   ├── generation_agent.py
│   │   ├── review_agent.py
│   │   └── ppt_agent.py
│   └── tools/
│       ├── llm_client.py
│       ├── rag_tools.py
│       ├── template_tools.py
│       └── file_output.py
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api/
│       │   ├── client.ts
│       │   ├── projects.ts
│       │   ├── tasks.ts
│       │   ├── files.ts
│       │   └── rag.ts
│       ├── pages/
│       │   ├── ProjectCreate.tsx
│       │   ├── FileUpload.tsx
│       │   ├── TaskExecute.tsx
│       │   ├── ResultDownload.tsx
│       │   └── ReviewReport.tsx
│       ├── components/
│       │   ├── Layout.tsx
│       │   ├── ProgressPanel.tsx
│       │   ├── ReviewIssueTable.tsx
│       │   ├── FileUploader.tsx
│       │   └── StatusBadge.tsx
│       ├── hooks/
│       │   ├── useTaskProgress.ts
│       │   └── useProject.ts
│       ├── store/
│       │   └── projectStore.ts
│       └── types/
│           └── index.ts
│
├── workspace/               # git ignore
│   └── {project_id}/
│       ├── inputs/
│       ├── vector_store/
│       ├── drafts/
│       └── outputs/
│
├── examples/
│   ├── inputs/
│   └── outputs/
│
└── tests/
    ├── conftest.py
    ├── unit/
    └── integration/
```

---

## 4. 核心数据模型

### ProjectProfile
```python
class ProjectProfile(BaseModel):
    project_id: str
    project_name: str
    bidder_name: str
    tender_org: str
    project_type: str
    budget: Optional[float]
    deadline: Optional[date]
    special_requirements: list[str]
    metadata: dict[str, Any]
```

### OutlineItem（Workflow A 大纲单元）
```python
# outline.json 的元素格式，用户上传或前端填写
class OutlineItem(BaseModel):
    item_id: str                    # 唯一 ID，与 TemplateSection.section_id 对齐
    title: str                      # 章节标题
    level: int                      # 标题层级 1/2/3
    writing_instruction: str        # 写作指引，说明本章需要表达的核心内容
    key_points: list[str]           # 必须覆盖的要点列表
    word_limit: Optional[int]       # 字数限制
    children: list["OutlineItem"]   # 子章节
```
大纲来源：用户通过 `POST /files/upload/{project_id}` 上传 `outline.json`，`file_type="outline"`。
前端 TaskExecute 页可展示大纲预览，不需要在线编辑（MVP）。

### TemplateSection / TemplateSchema
```python
class TemplateSection(BaseModel):
    section_id: str
    title: str
    level: int                      # 1/2/3
    content_hint: str               # 从模板注释/占位文本提取的写作提示
    is_fixed: bool                  # True=固定内容不生成，False=需要 LLM 生成
    has_table: bool
    table_headers: list[str]
    # style_anchor: Word 段落样式名称字符串，如 "Heading 1"、"正文"、"表格内容"
    # 用于 assemble_doc 节点在写入 docx 时应用正确段落样式
    style_anchor: str
    parent_id: Optional[str]
    children: list["TemplateSection"]

class TemplateSchema(BaseModel):
    template_id: str
    file_path: str
    doc_type: Literal["bid_doc", "ppt"]
    sections: list[TemplateSection]
    # global_styles: 文档全局样式配置，键包括：
    #   font_family: str（正文字体，如 "宋体"）
    #   font_size: int（正文字号，单位磅）
    #   line_spacing: float（行距倍数）
    #   heading_styles: dict[int, str]（层级 -> 样式名）
    global_styles: dict[str, Any]
    placeholders: list[str]         # {{占位符}} 列表，如 {{项目名称}}
```

### EvidenceChunk
```python
class EvidenceChunk(BaseModel):
    chunk_id: str
    source_file: str
    page_num: Optional[int]
    content: str
    relevance_score: float
    rerank_score: Optional[float]
    metadata: dict[str, Any]
```

### DraftSection
```python
class DraftSection(BaseModel):
    section_id: str
    title: str
    content: str                       # 生成的正文内容
    evidence_refs: list[EvidenceChunk] # 支撑证据，可追溯
    unresolved_items: list[str]        # [待确认] 标记项列表
    token_usage: int
    status: Literal["draft", "confirmed", "rewrite_needed", "failed"]
    error_message: Optional[str]       # status="failed" 时填写失败原因
```

### ReviewIssue / ReviewReport
```python
class IssueSeverity(str, Enum):
    FATAL = "fatal"        # 废标风险
    HIGH = "high"          # 重大问题
    MEDIUM = "medium"      # 一般问题
    LOW = "low"            # 建议优化

class IssueCategory(str, Enum):
    COMPLETENESS = "completeness"
    CONSISTENCY = "consistency"
    COMPLIANCE = "compliance"
    EVIDENCE = "evidence"
    FORMAT = "format"
    FATAL_RISK = "fatal_risk"

class ReviewIssue(BaseModel):
    issue_id: str
    severity: IssueSeverity
    category: IssueCategory
    location: str                       # 章节标题 + 段落描述，如 "第3章技术方案 > 第2段"
    description: str
    evidence: Optional[str]             # RAG 检索到的支撑/反驳证据原文
    suggestion: str
    # auto_fixable: True 表示该问题可通过单章重写自动修复
    # 对应 Phase 2 的 POST /tasks/rewrite/{project_id} 接口
    # MVP 阶段前端只展示该标记，不触发自动修复
    auto_fixable: bool

class ReviewReport(BaseModel):
    report_id: str
    bid_file: str
    created_at: datetime
    issues: list[ReviewIssue]
    summary: dict[IssueSeverity, int]   # 各严重度问题数量统计
    fatal_count: int
    pass_rate: float                    # 0-100
```

### SlideSpec
```python
class SlideSpec(BaseModel):
    slide_index: int
    layout_name: str                    # 对应 PPT 模板的 slide layout 名称
    title: str
    body_points: list[str]
    has_table: bool
    table_data: Optional[list[list[str]]]
    speaker_notes: str
    # source_section_id: Workflow C extract_outline 步骤本地分配的章节 ID
    # 与 Workflow A 的 DraftSection.section_id 无关（bid.docx 可能来自外部）
    source_section_id: str
```

### WorkflowState（LangGraph TypedDict）
```python
class BaseWorkflowState(TypedDict):
    task_id: str
    project_id: str
    project_profile: ProjectProfile
    status: str                         # pending/running/completed/failed/cancelled
    error: Optional[str]
    progress: int                       # 0-100
    logs: list[str]
    cancel_requested: bool              # 协作式取消标志，节点执行前检查此标志

class GenerateBidDocState(BaseWorkflowState):
    template_schema: Optional[TemplateSchema]
    outline: Optional[list[OutlineItem]]
    draft_sections: list[DraftSection]
    unresolved_items: list[str]
    output_docx_path: Optional[str]
    generation_report: Optional[dict]

class ReviewBidDocState(BaseWorkflowState):
    bid_file_path: str
    review_rules: Optional[str]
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

---

## 5. API 设计

### 统一响应格式
```json
{
  "success": true,
  "data": {},
  "error": null,
  "message": "ok"
}
```

### 项目管理 `/api/v1/projects`
- `POST /projects` — 创建项目，传入 `ProjectProfile`
- `GET /projects` — 列出所有项目
- `GET /projects/{project_id}` — 项目详情
- `PUT /projects/{project_id}` — 更新项目元数据（名称、截止日期等）
- `DELETE /projects/{project_id}` — 删除项目及全部产物

### 文件管理 `/api/v1/files`

**`POST /files/upload/{project_id}`** — 上传文件

`file_type` 枚举及存储路径映射：

| file_type | 存储路径 | 说明 |
|-----------|----------|------|
| `template_docx` | `inputs/template.docx` | 竞标 Word 模板 |
| `ppt_template` | `inputs/ppt_template.pptx` | PPT 模板，Workflow C 必须 |
| `outline` | `inputs/outline.json` | 大纲 JSON，Workflow A 必须 |
| `project_info` | `inputs/project_info.json` | 项目信息 JSON |
| `review_rules` | `inputs/review_rules.md` | 校核规则文档（md/docx/pdf） |
| `bid_doc` | `inputs/bid_document.docx` | 已有竞标文件，Workflow B/C 使用 |
| `knowledge` | `inputs/knowledge/{filename}` | 知识库文档，可多次上传 |

- `GET /files/list/{project_id}` — 按 file_type 分组的文件列表
- `GET /files/download/{project_id}/{filename}` — 下载 outputs/ 目录下的输出文件

### 知识库 `/api/v1/rag`
- `POST /rag/ingest/{project_id}` — 触发知识库构建（异步，索引 inputs/knowledge/ 下所有文件）
- `GET /rag/status/{project_id}` — 构建状态（pending/building/ready/failed）
- `POST /rag/query/{project_id}` — 手动测试检索（调试用）

### 任务 `/api/v1/tasks`
- `POST /tasks/generate/{project_id}` — 触发 Workflow A
- `POST /tasks/review/{project_id}` — 触发 Workflow B
- `POST /tasks/ppt/{project_id}` — 触发 Workflow C
- `POST /tasks/rewrite/{project_id}` — Phase 2：单章重写（传入 section_id + issue_ids）
- `GET /tasks/{task_id}` — 任务状态 & 进度
- `GET /tasks/{task_id}/logs` — 任务运行日志
- `POST /tasks/{task_id}/cancel` — 请求取消任务（设置 cancel_requested=True，协作式）
- `GET /tasks/list/{project_id}` — 项目任务列表

**触发 Workflow A 请求体：**
```json
{
  "template_file": "template.docx",
  "outline_file": "outline.json",
  "options": {
    "max_tokens_per_section": 2000
  }
}
```

**任务状态响应：**
```json
{
  "task_id": "task_abc123",
  "workflow": "generate_bid_doc",
  "status": "running",
  "progress": 45,
  "current_step": "生成第3章：技术方案",
  "created_at": "2026-03-11T10:00:00",
  "updated_at": "2026-03-11T10:05:23"
}
```

### WebSocket `/api/v1/ws`

`WS /api/v1/ws/tasks/{task_id}` — 订阅任务实时进度

**推送消息格式（所有类型共用 envelope）：**
```json
{
  "type": "progress",
  "task_id": "task_abc123",
  "progress": 45,
  "message": "生成第3章：技术方案",
  "timestamp": "2026-03-11T10:05:23Z"
}
```

`type` 枚举：
- `progress` — 进度更新，含百分比和当前步骤描述
- `log` — 详细日志行（调试用），progress 字段为 null
- `step_complete` — 单个节点完成，含节点名称
- `error` — 工作流错误，message 含错误描述
- `done` — 工作流完成，message 含输出文件列表

---

## 6. 工作流设计

### Workflow A: generate_bid_doc（6节点，线性）

```
parse_template → load_outline → build_rag → generate_sections → assemble_doc → write_reports
```

**节点说明：**

| 节点 | 输入 | 输出 | 说明 |
|------|------|------|------|
| `parse_template` | template.docx | `TemplateSchema` | 提取章节树、样式、占位符 |
| `load_outline` | outline.json | `list[OutlineItem]` | 加载大纲，与 TemplateSchema 章节对齐 |
| `build_rag` | inputs/knowledge/ | FAISS 索引文件 | ingest 知识库文档，若索引已存在则跳过 |
| `generate_sections` | TemplateSchema + OutlineItems + FAISS | `list[DraftSection]` | 串行逐章生成（详见下方） |
| `assemble_doc` | DraftSections + TemplateSchema | bid_document.docx | 按模板样式组装 Word 文档 |
| `write_reports` | DraftSections | JSON 文件 | 输出 generation_report.json + unresolved_items.json |

**generate_sections 内部逻辑（每章）：**
1. 检查 `cancel_requested`，若为 True 则中止
2. RAG 检索（top-k 相关 chunks，rerank）
3. LLM 生成草稿（含重试，见错误处理策略）
4. 检查是否有 `[待确认]` 标记，写入 `unresolved_items`
5. 保存 `drafts/section_{id}.json`

**输出：** `bid_document.docx`、`generation_report.json`、`unresolved_items.json`

---

### Workflow B: review_bid_doc（5节点，含并行）

```
load_inputs → load_rag → run_checkers(parallel×6) → aggregate_issues → write_reports
```

**节点说明：**

| 节点 | 说明 |
|------|------|
| `load_inputs` | 读取 bid.docx（提取段落文本）+ review_rules 文件 |
| `load_rag` | 加载项目已有 FAISS 索引（不重建）；若索引不存在则报错提示先运行知识库构建 |
| `run_checkers` | 6 个检查器**并行执行**（见下方并行方案） |
| `aggregate_issues` | 合并 6 组 ReviewIssue 列表，去重（相同 location+category），按 severity 排序 |
| `write_reports` | 输出 review_report.json + review_report.md |

**并行检查器实现方案：**

使用 `asyncio.gather` 并行运行 6 个 `async` 检查函数，而非 LangGraph Send API（Send API 适用于动态 fan-out，此处检查器固定为 6 个，gather 更简洁）。在 LangGraph 节点 `run_checkers` 内部：

```python
async def run_checkers_node(state: ReviewBidDocState) -> ReviewBidDocState:
    results = await asyncio.gather(
        check_completeness(state),
        check_consistency(state),
        check_compliance(state),
        check_evidence(state),
        check_format(state),
        check_fatal_risk(state),
    )
    all_issues = [issue for checker_issues in results for issue in checker_issues]
    return {**state, "all_issues": all_issues}
```

每个检查函数签名：`async def check_xxx(state) -> list[ReviewIssue]`

**输出：** `review_report.json`、`review_report.md`

---

### Workflow C: bid_to_ppt（5节点，线性）

```
load_inputs → extract_outline → map_to_layout → render_slides → write_outputs
```

**节点说明：**

| 节点 | 说明 |
|------|------|
| `load_inputs` | 读取 bid.docx 段落结构 + ppt_template.pptx 的 slide layouts |
| `extract_outline` | LLM 从竞标文件提取 PPT 大纲，生成 `list[SlideSpec]`，受 `page_limit` 约束；`source_section_id` 为本步骤本地分配的 ID |
| `map_to_layout` | 将每个 SlideSpec.layout_name 匹配到 pptx 模板中最近似的 layout（按名称模糊匹配） |
| `render_slides` | python-pptx 逐页填充 title/body/table/notes |
| `write_outputs` | 输出 bid_briefing.pptx + ppt_outline.json |

**输出：** `bid_briefing.pptx`、`ppt_outline.json`

---

## 7. 错误处理与取消策略

### LLM 调用错误处理

**重试策略（统一在 `llm_client.py` 实现）：**
- 最大重试次数：3 次
- 退避策略：指数退避（1s → 2s → 4s）
- 重试触发条件：网络超时、rate limit（429）、服务不可用（503）
- 非重试条件：认证错误（401）、上下文超限（400）

**章节生成失败处理：**
- 3 次重试全部失败 → 该 DraftSection 状态设为 `"failed"`，`error_message` 记录原因
- 工作流**继续执行**后续章节（不整体中止）
- `assemble_doc` 节点遇到 `failed` 状态的章节：插入占位文本 `[本章节生成失败，请人工补写]`
- `generation_report.json` 记录所有 `failed` 章节列表

### 任务取消

- `POST /tasks/{task_id}/cancel` 将 SQLite 中 `cancel_requested` 字段设为 True
- 每个 LangGraph 节点执行前检查 `state["cancel_requested"]`
- 检测到取消 → 将任务状态设为 `"cancelled"`，保存已完成的中间产物，WebSocket 推送 `{"type": "done", "message": "任务已取消"}`
- 取消是协作式（cooperative），不强制中断正在执行的单次 LLM 调用

---

## 8. 关键约束

1. 高风险信息（资质、案例、参数、承诺）不得无依据编造，证据不足时标记 `[待确认]`
2. 每个 DraftSection 保留 `evidence_refs`，支持追溯
3. 所有中间产物落盘（`workspace/{project_id}/drafts/`）
4. Prompt 统一在 `config/prompts/` 目录管理，业务代码不出现裸字符串
5. LLM 接口通过 `openai` SDK + `base_url` 配置，无缝切换后端

---

## 9. 实现阶段

### Phase 1（核心骨架）
- 数据模型（含 OutlineItem）
- RAG ingest/retrieve（FAISS + bge-m3）
- 模板解析（TemplateSchema 提取）
- docx 章节生成（Workflow A）
- 基础 API + SQLite 持久化

### Phase 2（校核工作流）
- Workflow B（6检查器 asyncio.gather 并行）
- 结构化 review report 输出
- `POST /tasks/rewrite/{project_id}` 单章重写接口

### Phase 3（PPT + 前端）
- Workflow C（bid_to_ppt）
- PPT 模板布局映射
- React 前端 5 页（含 WebSocket 进度）
- 结果文件下载
