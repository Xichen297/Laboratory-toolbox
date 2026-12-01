"""招聘岗位相关 Schema。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobBase(BaseModel):
    title: str = ""
    company: str = ""
    position: list[str] = Field(default_factory=list)
    position_details: list[dict] = Field(default_factory=list)
    type: str = "其他"
    category: list[str] = Field(default_factory=list)
    description: str = ""
    requirements: list[str] = Field(default_factory=list)
    degree: list[str] = Field(default_factory=list)
    majors: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    salary: str = ""
    publish_time: datetime | None = None
    deadline: datetime | None = None
    source_id: str = ""
    source_url: str = ""
    original_url: str = ""
    application_url: str = ""
    source_urls: list[str] = Field(default_factory=list)
    content_hash: str = ""
    match_score: float = 0.0
    match_reasons: list[str] = Field(default_factory=list)
    is_read: bool = False
    is_favorite: bool = False
    duplicate_count: int = 1


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    is_read: bool | None = None
    is_favorite: bool | None = None


class JobOut(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    total: int
    items: list[JobOut]
    page: int
    page_size: int
