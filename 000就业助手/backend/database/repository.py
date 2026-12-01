"""数据访问层：提供对 Job / Event / Source / UserProfile 的 CRUD 与查询。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Select, String, cast, func, or_, select
from sqlalchemy.orm import Session

from backend.models.event import Event
from backend.models.job import Job
from backend.models.source import Source
from backend.models.user_profile import UserProfile


# ---------------------------------------------------------------- Job
def get_job_by_id(db: Session, job_id: int) -> Job | None:
    return db.get(Job, job_id)


def get_job_by_hash(db: Session, content_hash: str) -> Job | None:
    return db.scalar(select(Job).where(Job.content_hash == content_hash))


def create_job(db: Session, data: dict[str, Any], *, commit: bool = True) -> Job:
    job = Job(**data)
    db.add(job)
    if commit:
        db.commit()
        db.refresh(job)
    else:
        db.flush()
    return job


def update_job(db: Session, job: Job, data: dict[str, Any]) -> Job:
    for key, value in data.items():
        if value is not None:
            setattr(job, key, value)
    job.updated_at = datetime.now()
    db.commit()
    db.refresh(job)
    return job


def merge_job_source(db: Session, job: Job, source_url: str, *, commit: bool = True) -> None:
    """将重复来源合并到已有岗位（多来源去重）。"""
    if not source_url:
        return
    urls = set(job.source_urls or [])
    if job.original_url:
        urls.add(job.original_url)
    if source_url in urls:
        return
    urls.add(source_url)
    job.source_urls = sorted(urls)
    job.duplicate_count = max(len(urls), 1)
    job.updated_at = datetime.now()
    if commit:
        db.commit()
    else:
        db.flush()


def query_jobs(
    db: Session,
    *,
    search: str | None = None,
    type_filter: str | None = None,
    category: str | None = None,
    favorite_only: bool = False,
    unread_only: bool = False,
    high_match_only: bool = False,
    min_score: float | None = None,
    deadline_before: datetime | None = None,
    deadline_after: datetime | None = None,
    sort: str = "created_at_desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Job], int]:
    stmt: Select = select(Job)

    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(
                Job.title.like(like),
                Job.company.like(like),
                Job.description.like(like),
                cast(Job.position, String).like(like),
                cast(Job.position_details, String).like(like),
                cast(Job.locations, String).like(like),
                cast(Job.category, String).like(like),
            )
        )
    if type_filter:
        stmt = stmt.where(Job.type == type_filter)
    if category:
        stmt = stmt.where(cast(Job.category, String).like(f"%{category}%"))
    if favorite_only:
        stmt = stmt.where(Job.is_favorite.is_(True))
    if unread_only:
        stmt = stmt.where(Job.is_read.is_(False))
    if high_match_only or min_score is not None:
        threshold = min_score if min_score is not None else 70
        stmt = stmt.where(Job.match_score >= threshold)
    if deadline_before:
        stmt = stmt.where(Job.deadline <= deadline_before)
    if deadline_after:
        stmt = stmt.where(Job.deadline >= deadline_after)

    # 排序
    sort_map = {
        "created_at_desc": Job.created_at.desc(),
        "created_at_asc": Job.created_at.asc(),
        "match_score": Job.match_score.desc(),
        "deadline": Job.deadline.asc(),
        "company": Job.company.asc(),
    }
    stmt = stmt.order_by(sort_map.get(sort, Job.created_at.desc()))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    items = list(db.scalars(stmt))
    return items, total


# ---------------------------------------------------------------- Event
def get_event_by_id(db: Session, event_id: int) -> Event | None:
    return db.get(Event, event_id)


def get_event_by_hash(db: Session, content_hash: str) -> Event | None:
    return db.scalar(select(Event).where(Event.content_hash == content_hash))


def create_event(db: Session, data: dict[str, Any]) -> Event:
    event = Event(**data)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def query_events(
    db: Session,
    *,
    search: str | None = None,
    time_range: str | None = None,  # today/tomorrow/week/month/all
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Event], int]:
    stmt: Select = select(Event)

    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(Event.title.like(like), Event.company.like(like), Event.location.like(like))
        )

    now = datetime.now()
    if time_range == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        stmt = stmt.where(Event.start_time >= start, Event.start_time < end)
    elif time_range == "tomorrow":
        start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        stmt = stmt.where(Event.start_time >= start, Event.start_time < end)
    elif time_range == "week":
        stmt = stmt.where(Event.start_time >= now, Event.start_time <= now + timedelta(days=7))
    elif time_range == "month":
        stmt = stmt.where(Event.start_time >= now, Event.start_time <= now + timedelta(days=30))

    stmt = stmt.order_by(Event.start_time.asc())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    items = list(db.scalars(stmt))
    return items, total


# ---------------------------------------------------------------- Source
def get_sources(db: Session, enabled_only: bool = False) -> list[Source]:
    stmt = select(Source)
    if enabled_only:
        stmt = stmt.where(Source.enabled.is_(True))
    return list(db.scalars(stmt))


def get_source_by_id(db: Session, source_id: str) -> Source | None:
    return db.get(Source, source_id)


def upsert_source(db: Session, source_id: str, data: dict[str, Any]) -> Source:
    source = db.get(Source, source_id)
    if source is None:
        source = Source(id=source_id, **data)
        db.add(source)
    else:
        for key, value in data.items():
            setattr(source, key, value)
    db.commit()
    db.refresh(source)
    return source


def update_source_status(
    db: Session,
    source_id: str,
    *,
    status: str,
    message: str = "",
    new_count: int = 0,
) -> None:
    source = db.get(Source, source_id)
    if source:
        source.last_run_at = datetime.now()
        source.last_status = status
        source.last_message = message[:500]
        source.last_new_count = new_count
        db.commit()


# ---------------------------------------------------------------- Profile
def get_profile(db: Session) -> UserProfile:
    profile = db.scalar(select(UserProfile).order_by(UserProfile.id.asc()))
    if profile is None:
        profile = UserProfile()
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(db: Session, profile: UserProfile, data: dict[str, Any]) -> UserProfile:
    for key, value in data.items():
        setattr(profile, key, value)
    profile.updated_at = datetime.now()
    db.commit()
    db.refresh(profile)
    return profile


# ---------------------------------------------------------------- Stats
def get_stats(db: Session) -> dict[str, Any]:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_start = today_start + timedelta(days=1)

    total_jobs = db.scalar(select(func.count()).select_from(Job)) or 0
    total_events = db.scalar(select(func.count()).select_from(Event)) or 0
    today_jobs = (
        db.scalar(
            select(func.count()).select_from(Job).where(
                or_(
                    (Job.publish_time >= today_start) & (Job.publish_time < tomorrow_start),
                    (Job.publish_time.is_(None)) & (Job.created_at >= today_start),
                )
            )
        )
        or 0
    )
    today_events = (
        db.scalar(
            select(func.count()).select_from(Event).where(
                or_(
                    (Event.start_time >= today_start) & (Event.start_time < tomorrow_start),
                    (Event.start_time.is_(None)) & (Event.created_at >= today_start),
                )
            )
        )
        or 0
    )
    high_match = (
        db.scalar(select(func.count()).select_from(Job).where(Job.match_score >= 70)) or 0
    )
    favorite = db.scalar(select(func.count()).select_from(Job).where(Job.is_favorite.is_(True))) or 0
    unread = db.scalar(select(func.count()).select_from(Job).where(Job.is_read.is_(False))) or 0

    # 按类型统计
    type_rows = db.execute(select(Job.type, func.count()).group_by(Job.type)).all()
    type_stats = {t: c for t, c in type_rows}

    return {
        "total_jobs": total_jobs,
        "total_events": total_events,
        "today_jobs": today_jobs,
        "today_events": today_events,
        "high_match": high_match,
        "favorite": favorite,
        "unread": unread,
        "type_stats": type_stats,
    }
