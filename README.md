# 辅助竞标 Agent 系统 MVP

面向竞标文件生产与校核的 Agent 系统，Phase 1 实现了文档生成工作流核心骨架。

## 快速开始

### 1. 安装依赖

```bash
pip install -e ".[dev]"
```

### 2. 配置环境

```bash
cp .env.example .env
# 编辑 .env，设置 LLM_BASE_URL 等配置
```

### 3. 启动服务

```bash
python -m backend.main
```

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

```bash
pytest tests/ -v
```
