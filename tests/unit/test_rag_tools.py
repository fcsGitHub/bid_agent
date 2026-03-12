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
