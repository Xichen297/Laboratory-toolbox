"""宣讲会 API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database import repository
from backend.database.database import get_db
from backend.schemas.event import EventListResponse, EventOut
from backend.services.ics_service import event_to_ics, events_to_ics

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("", response_model=EventListResponse)
def list_events(
    db: Session = Depends(get_db),
    search: str | None = None,
    time_range: str | None = Query(None, alias="range"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    items, total = repository.query_events(
        db, search=search, time_range=time_range, page=page, page_size=page_size
    )
    return EventListResponse(
        total=total,
        items=[EventOut.model_validate(e) for e in items],
        page=page,
        page_size=page_size,
    )


@router.get("/export/ics")
def export_all_ics(db: Session = Depends(get_db)):
    items, _ = repository.query_events(db, time_range="month", page=1, page_size=200)
    ics = events_to_ics(items)
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="jobradar_events.ics"'},
    )


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = repository.get_event_by_id(db, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="宣讲会不存在")
    return EventOut.model_validate(event)


@router.get("/{event_id}/ics")
def get_event_ics(event_id: int, db: Session = Depends(get_db)):
    event = repository.get_event_by_id(db, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="宣讲会不存在")
    ics = event_to_ics(event)
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="event_{event_id}.ics"'},
    )
