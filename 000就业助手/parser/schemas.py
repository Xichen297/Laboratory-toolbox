"""统一解析层的数据结构。

所有信息源（RSS/HTML/API/Playwright）抓取后统一转换为 RawJob / RawEvent，
再由 Normalizer 归一化为数据库模型。
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RawJob(BaseModel):
    """原始招聘信息（未归一化）。"""

    title: str = ""
    company: str = ""
    position: str | list[str] = ""
    position_details: list[dict] = Field(default_factory=list)
    type: str = ""                  # 校招/社招/实习/网申/其他
    category: str | list[str] = ""  # AI/大模型/算法/通信/...
    description: str = ""
    requirements: list[str] = Field(default_factory=list)

    degree: str | list[str] = ""
    majors: str | list[str] = ""
    locations: str | list[str] = ""
    salary: str = ""

    publish_time: str | datetime | None = None
    deadline: str | datetime | None = None

    source_id: str = ""
    source_url: str = ""
    original_url: str = ""
    application_url: str = ""

    # 供归一化使用的原始文本
    raw_text: str = ""
    extra: dict = Field(default_factory=dict)


class RawEvent(BaseModel):
    """原始宣讲会信息。"""

    title: str = ""
    company: str = ""
    event_type: str = "宣讲会"

    start_time: str | datetime | None = None
    end_time: str | datetime | None = None

    location: str = ""
    campus: str = ""
    online: bool = False
    registration_url: str = ""
    description: str = ""

    source_id: str = ""
    source_url: str = ""

    raw_text: str = ""
    extra: dict = Field(default_factory=dict)


class LLMJobExtraction(BaseModel):
    """LLM 结构化解析输出（严格 JSON 校验）。"""

    company: str = ""
    title: str = ""
    position: list[str] = Field(default_factory=list)
    type: str = ""
    category: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    degree: list[str] = Field(default_factory=list)
    majors: list[str] = Field(default_factory=list)
    deadline: str = ""
    publish_time: str = ""
    event_time: str = ""
    event_location: str = ""
    requirements: list[str] = Field(default_factory=list)
