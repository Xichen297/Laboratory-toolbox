"""宣讲会/招聘会模型。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.database import Base


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(512), index=True)
    company: Mapped[str] = mapped_column(String(255), index=True, default="")

    # 线下宣讲会/线上宣讲会/双选会/招聘会/企业宣讲/校园招聘活动
    event_type: Mapped[str] = mapped_column(String(64), default="宣讲会", index=True)

    start_time: Mapped[datetime | None] = mapped_column(DateTime, index=True, nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    location: Mapped[str] = mapped_column(String(512), default="")
    campus: Mapped[str] = mapped_column(String(255), default="")
    online: Mapped[bool] = mapped_column(Boolean, default=False)

    registration_url: Mapped[str] = mapped_column(String(1024), default="")
    description: Mapped[str] = mapped_column(Text, default="")

    source_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    source_url: Mapped[str] = mapped_column(String(1024), default="")
    content_hash: Mapped[str] = mapped_column(String(64), index=True, unique=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
