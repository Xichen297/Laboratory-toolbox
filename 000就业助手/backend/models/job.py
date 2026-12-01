"""招聘岗位模型。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(512), index=True)
    company: Mapped[str] = mapped_column(String(255), index=True, default="")

    # 岗位名称（可能多个）
    position: Mapped[list] = mapped_column(JSON, default=list)

    # 岗位明细：每个企业岗位的名称、薪资、地点、学历、专业、链接等
    position_details: Mapped[list] = mapped_column(JSON, default=list)

    # 招聘类型：校招/社招/实习/网申/其他
    type: Mapped[str] = mapped_column(String(32), index=True, default="其他")

    # 岗位方向分类：AI/大模型/AI Infra/算子开发/算法/通信/软件开发/硬件/芯片/其他
    category: Mapped[list] = mapped_column(JSON, default=list)

    description: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[list] = mapped_column(JSON, default=list)

    degree: Mapped[list] = mapped_column(JSON, default=list)      # 学历要求
    majors: Mapped[list] = mapped_column(JSON, default=list)      # 专业要求
    locations: Mapped[list] = mapped_column(JSON, default=list)   # 工作地点
    salary: Mapped[str] = mapped_column(String(255), default="")

    publish_time: Mapped[datetime | None] = mapped_column(DateTime, index=True, nullable=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, index=True, nullable=True)

    source_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    source_url: Mapped[str] = mapped_column(String(1024), default="")  # 信息源主页
    original_url: Mapped[str] = mapped_column(String(1024), default="")  # 原文链接
    application_url: Mapped[str] = mapped_column(String(1024), default="")  # 网申/投递链接
    source_urls: Mapped[list] = mapped_column(JSON, default=list)  # 合并后的多来源 URL

    content_hash: Mapped[str] = mapped_column(String(64), index=True, unique=True)
    match_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    match_reasons: Mapped[list] = mapped_column(JSON, default=list)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    # 去重相关：来源计数
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1)
