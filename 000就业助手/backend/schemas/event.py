"""宣讲会相关 Schema。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EventCreate(BaseModel):
    title: str = ""
    company: str = ""
    event_type: str = "宣讲会"
    start_time: datetime | None = None
    end_time: datetime | None = None
    location: str = ""
    campus: str = ""
    online: bool = False
    registration_url: str = ""
    description: str = ""
    source_id: str = ""
    source_url: str = ""
    content_hash: str = ""


class EventOut(EventCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class EventListResponse(BaseModel):
    total: int
    items: list[EventOut]
    page: int
    page_size: int
