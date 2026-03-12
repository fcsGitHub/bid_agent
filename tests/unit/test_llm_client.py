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
    with patch("sentence_transformers.SentenceTransformer") as mock_st:
        mock_instance = MagicMock()
        import numpy as np
        mock_instance.encode.return_value = np.array([[0.1, 0.2, 0.3]])
        mock_st.return_value = mock_instance
        from backend.tools.llm_client import LocalEmbedder
        embedder = LocalEmbedder("BAAI/bge-m3")
        result = embedder.embed(["test text"])
    assert len(result) == 1
    assert len(result[0]) == 3
