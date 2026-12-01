"""岗位 API。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import repository
from backend.database.database import get_db
from backend.schemas.job import JobListResponse, JobOut, JobUpdate

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=JobListResponse)
def list_jobs(
    db: Session = Depends(get_db),
    search: str | None = None,
    type: str | None = Query(None, alias="type"),
    category: str | None = None,
    favorite: bool = False,
    unread: bool = False,
    high_match: bool = False,
    min_score: float | None = None,
    deadline_before: datetime | None = None,
    sort: str = "created_at_desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = repository.query_jobs(
        db,
        search=search,
        type_filter=type,
        category=category,
        favorite_only=favorite,
        unread_only=unread,
        high_match_only=high_match,
        min_score=min_score,
        deadline_before=deadline_before,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return JobListResponse(
        total=total,
        items=[JobOut.model_validate(j) for j in items],
        page=page,
        page_size=page_size,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = repository.get_job_by_id(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    return JobOut.model_validate(job)


@router.post("/{job_id}/favorite", response_model=JobOut)
def toggle_favorite(job_id: int, body: JobUpdate | None = None, db: Session = Depends(get_db)):
    job = repository.get_job_by_id(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    data = {}
    if body and body.is_favorite is not None:
        data["is_favorite"] = body.is_favorite
    else:
        data["is_favorite"] = not job.is_favorite
    job = repository.update_job(db, job, data)
    return JobOut.model_validate(job)


@router.post("/{job_id}/read", response_model=JobOut)
def mark_read(job_id: int, body: JobUpdate | None = None, db: Session = Depends(get_db)):
    job = repository.get_job_by_id(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    data = {}
    if body and body.is_read is not None:
        data["is_read"] = body.is_read
    else:
        data["is_read"] = True
    job = repository.update_job(db, job, data)
    return JobOut.model_validate(job)
