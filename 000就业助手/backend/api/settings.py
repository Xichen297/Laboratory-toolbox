"""个人画像与网络设置 API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.config import network_config
from backend.database import repository
from backend.database.database import get_db
from backend.schemas.profile import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/network")
def get_network_config():
    """返回当前网络/广播配置。"""
    return {
        "broadcast": network_config.broadcast,
        "host": network_config.effective_host,
        "port": network_config.port,
        "frontend_port": network_config.frontend_port,
    }


@router.get("/profile", response_model=ProfileOut)
def get_profile(db: Session = Depends(get_db)):
    profile = repository.get_profile(db)
    return ProfileOut.model_validate(profile)


@router.put("/profile", response_model=ProfileOut)
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db)):
    profile = repository.get_profile(db)
    profile = repository.update_profile(db, profile, body.model_dump())
    return ProfileOut.model_validate(profile)
