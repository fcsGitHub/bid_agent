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
