"""去重服务：多级去重判断。"""
from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.database.repository import merge_job_source
from backend.models.job import Job
from dedup.similarity import is_duplicate as fuzzy_is_duplicate
from dedup.url_dedup import canonical_url


def find_duplicate_job(
    db: Session,
    *,
    content_hash: str,
    original_url: str = "",
    title: str = "",
    company: str = "",
) -> Job | None:
    """多级去重：内容 hash -> URL -> 标题+公司模糊匹配。"""
    # 一级/二级：内容 hash
    existing = db.scalar(select(Job).where(Job.content_hash == content_hash))
    if existing:
        return existing

    # 一级：URL 去重（数据库查询，避免批量入库时反复全表扫描）
    if original_url:
        canon = canonical_url(original_url)
        url_conditions = [Job.original_url == original_url, Job.original_url == canon]
        existing = db.scalar(select(Job).where(or_(*url_conditions)))
        if existing:
            return existing

    # 三级/四级：标题 + 公司 模糊匹配
    if title:
        recent_jobs = list(
            db.scalars(
                select(Job)
                .where(Job.title != "")
                .order_by(Job.created_at.desc())
                .limit(500)
            )
        )
        for job in recent_jobs:
            if fuzzy_is_duplicate(
                title_a=title,
                title_b=job.title,
                company_a=company,
                company_b=job.company,
            ):
                return job

    return None


def merge_duplicate(db: Session, existing: Job, source_url: str) -> None:
    """合并重复来源。"""
    if source_url:
        merge_job_source(db, existing, source_url)
