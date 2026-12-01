"""信息源与统计 API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import repository
from backend.database.database import get_db
from backend.schemas.source import SourceOut
from backend.services import crawler_service

router = APIRouter(prefix="/api", tags=["sources"])


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    sources = repository.get_sources(db)
    return [SourceOut.model_validate(s) for s in sources]


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    return repository.get_stats(db)


@router.post("/crawl")
async def trigger_crawl(source_id: str | None = None, db: Session = Depends(get_db)):
    """手动触发抓取。source_id 为空则抓取全部。"""
    results = await crawler_service.crawl_all_sources(db, source_id=source_id)
    return {"results": results}
