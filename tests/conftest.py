import pytest
from pathlib import Path


@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    for d in ("inputs", "inputs/knowledge", "vector_store", "drafts", "outputs"):
        (tmp_path / d).mkdir(parents=True)
    return tmp_path
