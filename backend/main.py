"""FastAPI 应用主入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1 import projects, files, rag, tasks, ws
from backend.db.database import init_db
from config.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    """工厂函数，便于测试时注入配置。"""
    app = FastAPI(
        title="辅助竞标 Agent 系统",
        version="0.1.0",
        description="竞标文件生产与校核 Agent MVP",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health():
        return {"success": True, "message": "ok"}

    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(files.router, prefix="/api/v1")
    app.include_router(rag.router, prefix="/api/v1")
    app.include_router(tasks.router, prefix="/api/v1")
    app.include_router(ws.router, prefix="/api/v1")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
