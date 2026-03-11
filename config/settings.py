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
