"""信息源模型（与 sources.yaml 同步）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.database import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    type: Mapped[str] = mapped_column(String(32), default="html")  # html/rss/api/playwright/demo
    url: Mapped[str] = mapped_column(String(1024), default="")
    interval: Mapped[int] = mapped_column(Integer, default=60)     # 分钟
    category: Mapped[str] = mapped_column(String(64), default="校招")
    config: Mapped[dict] = mapped_column(JSON, default=dict)

    # 运行状态
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_status: Mapped[str] = mapped_column(String(32), default="")  # success/failed/never
    last_message: Mapped[str] = mapped_column(String(512), default="")
    last_new_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
