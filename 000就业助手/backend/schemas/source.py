"""信息源相关 Schema。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    enabled: bool
    type: str
    url: str
    interval: int
    category: str
    config: dict
    last_run_at: datetime | None = None
    last_status: str = ""
    last_message: str = ""
    last_new_count: int = 0


class SourceRunStatus(BaseModel):
    source_id: str
    status: str
    message: str
    new_count: int
    timestamp: datetime
