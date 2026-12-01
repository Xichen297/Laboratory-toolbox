"""个人画像 Schema。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProfileUpdate(BaseModel):
    degree: list[str] = Field(default_factory=list)
    majors: list[str] = Field(default_factory=list)
    target_companies: list[str] = Field(default_factory=list)
    target_positions: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)


class ProfileOut(ProfileUpdate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
