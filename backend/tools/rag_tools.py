"""RAG 知识库工具：文档加载、切分、FAISS 索引构建与检索。

支持文件类型：.txt, .md, .docx, .pdf
Embedding：本地 LocalEmbedder 或 API（通过 embed() 接口统一）
Reranker：可选 LocalReranker
"""

from __future__ import annotations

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
