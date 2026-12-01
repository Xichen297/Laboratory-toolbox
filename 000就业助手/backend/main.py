"""JobRadar 后端入口。

运行方式：
    python backend/main.py
或  uvicorn backend.main:app --reload
"""
from __future__ import annotations

import sys
from pathlib import Path

# 将项目根目录加入 sys.path，保证 `from backend.xxx` / `from crawler.xxx` 可用
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from backend.api import events, jobs, settings, sources  # noqa: E402
from backend.config import settings as app_settings  # noqa: E402
from backend.database.database import SessionLocal, init_db  # noqa: E402
from backend.logging_config import setup_logging  # noqa: E402
from backend.services.config_service import (  # noqa: E402
    ensure_profile_seeded,
    sync_sources_to_db,
)

setup_logging()

FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时初始化
    init_db()
    db = SessionLocal()
    try:
        sync_sources_to_db(db)
        ensure_profile_seeded(db)
    finally:
        db.close()

    # 可选：启动定时调度器（测试环境可禁用）
    import os

    if os.environ.get("JOBRADAR_DISABLE_SCHEDULER") != "1":
        try:
            from scheduler.scheduler import start_scheduler

            start_scheduler(interval_minutes=30, daily_hour=8)
        except Exception:  # noqa: BLE001
            from loguru import logger

            logger.warning("调度器启动失败（不影响服务运行）")

    yield

    try:
        from scheduler.scheduler import stop_scheduler

        stop_scheduler()
    except Exception:  # noqa: BLE001
        pass


app = FastAPI(
    title="JobRadar 就业情报助手",
    version="0.1.0",
    description="本地就业信息自动聚合系统",
    lifespan=lifespan,
)

# CORS：允许前端开发服务器访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(jobs.router)
app.include_router(events.router)
app.include_router(sources.router)
app.include_router(settings.router)

# 静态资源（前端构建产物）
if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "jobradar"}


@app.get("/")
def index():
    """返回前端构建产物（若已构建）。"""
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {
        "message": "JobRadar 后端已启动。前端尚未构建，请访问 http://localhost:5175 或运行 `cd frontend && npm run build`。",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    from backend.config import network_config

    uvicorn.run(
        "backend.main:app",
        host=network_config.effective_host,
        port=network_config.port,
        reload=False,
    )
