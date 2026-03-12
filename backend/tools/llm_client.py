"""统一 LLM 和 Embedding 调用封装。

LLM：通过 openai SDK + base_url 支持 Ollama/vLLM/SGLang/国内 API。
Embedding：支持本地 sentence-transformers 和 API 两种模式。
重试：tenacity 指数退避，最多 3 次。
"""

from __future__ import annotations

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
