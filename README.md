# 辅助竞标 Agent 系统 MVP

面向竞标文件生产与校核的 Agent 系统，支持三条 LangGraph 工作流：

- **Workflow A**：根据大纲和本地知识库，生成 Word 格式竞标文件
- **Workflow B**：对竞标文件进行 6 维并行校核，输出结构化问题报告
- **Workflow C**：根据竞标文件自动生成汇报 PPT

## 快速开始

### 1. 安装后端依赖

```bash
pip install -e ".[dev]"
```

### 2. 配置环境

```bash
cp .env.example .env
# 编辑 .env，设置 LLM_BASE_URL、LLM_MODEL_NAME 等
```

### 3. 启动后端服务

```bash
python -m backend.main
# API 文档：http://localhost:8000/docs
```

### 4. 启动前端（开发模式）

```bash
cd frontend
npm install
npm run dev
# 访问：http://localhost:5173
```

### 5. 一键启动（Docker Compose）

```bash
docker-compose up --build
# 前端：http://localhost:5173
# 后端 API：http://localhost:8000/docs
```

## 工作流说明

### Workflow A：生成竞标文档

1. **创建项目**：`POST /api/v1/projects`
2. **上传文件**：`POST /api/v1/files/upload/{project_id}`
   - `template`：竞标模板 `.docx`
   - `outline`：章节大纲 `.json`
   - `knowledge`：知识库文档（`.txt` / `.md` / `.pdf`，可多个）
3. **构建向量索引**：`POST /api/v1/rag/ingest/{project_id}`
4. **触发生成**：`POST /api/v1/tasks/generate/{project_id}`
5. **查看进度**：`GET /api/v1/tasks/{task_id}` 或 WebSocket `/api/v1/ws/tasks/{task_id}`
6. **下载结果**：`GET /api/v1/files/download/{project_id}/outputs/bid_document.docx`

### Workflow B：校核投标文档

1. 上传已生成或已有的 `bid_document.docx` 和 `review_rules.md`
2. **触发校核**：`POST /api/v1/tasks/review/{project_id}`
3. 报告保存至 `workspace/{project_id}/outputs/review_report.json` 和 `.md`
4. **单章重写**：`POST /api/v1/tasks/rewrite/{project_id}`（传入 `section_id` + `issue_ids`）

### Workflow C：生成汇报 PPT

1. 上传 `ppt_template.pptx`
2. **触发生成**：`POST /api/v1/tasks/ppt/{project_id}`
3. PPT 保存至 `workspace/{project_id}/outputs/bid_briefing.pptx`

## 支持的 LLM 后端

通过 `.env` 配置 `LLM_BASE_URL` 切换：

| 后端 | BASE_URL |
|------|---------|
| Ollama | `http://localhost:11434/v1` |
| vLLM | `http://localhost:8000/v1` |
| SGLang | `http://localhost:30000/v1` |
| DeepSeek | `https://api.deepseek.com` |
| OpenAI | `https://api.openai.com/v1` |

## 运行测试

```bash
# 全量测试（59 个）
pytest tests/ -v

# 带覆盖率
pytest tests/ --cov=backend --cov-report=term-missing
```

## 目录结构

```
writing_agent/
├── backend/
│   ├── api/v1/          # FastAPI 路由（projects/tasks/files/rag/ws）
│   ├── db/              # SQLite + SQLAlchemy CRUD
│   ├── models/          # Pydantic v2 数据模型
│   ├── tools/           # LLM 客户端、RAG、文件输出工具
│   └── workflows/       # LangGraph 工作流 A/B/C
├── config/
│   ├── settings.py
│   └── prompts/         # Jinja2 提示模板（generation/review/ppt）
├── frontend/
│   └── src/
│       ├── api/         # axios 请求封装
│       ├── components/  # 通用组件
│       ├── hooks/       # useTaskProgress（WebSocket）
│       ├── pages/       # 5 个页面
│       ├── store/       # Zustand 状态管理
│       └── types/       # TypeScript 接口定义
└── tests/
    ├── unit/            # 工具、模型、提示词单元测试
    └── integration/     # API + 工作流集成测试
```
