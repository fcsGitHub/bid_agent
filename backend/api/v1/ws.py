"""WebSocket 任务进度推送。"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.db.database import SessionLocal
from backend.db import crud

router = APIRouter(prefix="/ws", tags=["websocket"])


@router.websocket("/tasks/{task_id}")
async def task_progress_ws(websocket: WebSocket, task_id: str):
    """订阅任务实时进度，每秒推送一次状态，任务完成或断开时关闭。"""
    await websocket.accept()
    try:
        last_progress = -1
        while True:
            with SessionLocal() as db:
                record = crud.get_task(db, task_id)

            if record is None:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "task_id": task_id,
                    "progress": None,
                    "message": "任务不存在",
                    "timestamp": datetime.utcnow().isoformat(),
                }))
                break

            if record.progress != last_progress:
                last_progress = record.progress
                await websocket.send_text(json.dumps({
                    "type": "progress",
                    "task_id": task_id,
                    "progress": record.progress,
                    "message": record.current_step,
                    "timestamp": datetime.utcnow().isoformat(),
                }))

            if record.status in ("completed", "failed", "cancelled"):
                await websocket.send_text(json.dumps({
                    "type": "done",
                    "task_id": task_id,
                    "progress": record.progress,
                    "message": f"任务{record.status}：{record.current_step}",
                    "timestamp": datetime.utcnow().isoformat(),
                }))
                break

            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
