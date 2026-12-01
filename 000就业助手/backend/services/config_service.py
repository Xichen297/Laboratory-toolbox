"""配置服务：从 YAML 加载信息源与个人画像，并同步到数据库。"""
from __future__ import annotations

import os
from typing import Any

import yaml
from sqlalchemy.orm import Session

from backend.config import CONFIG_DIR, network_config
from backend.database import repository
from backend.database.repository import upsert_source


def load_yaml(path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


def load_sources_config() -> list[dict[str, Any]]:
    """加载信息源：sources.yaml 为主，network.yaml 的 sources 追加合并。

    id 相同时以 sources.yaml 为准。
    """
    data = load_yaml(CONFIG_DIR / "sources.yaml")
    sources = list(data.get("sources", []))

    existing_ids = {s.get("id") for s in sources}
    for item in network_config.sources:
        if item.get("id") and item.get("id") not in existing_ids:
            sources.append(item)
            existing_ids.add(item.get("id"))

    # 测试模式：仅保留 demo 源，避免访问真实网站/外部 LLM
    if os.environ.get("JOBRADAR_TEST_MODE") == "1":
        sources = [s for s in sources if s.get("type") == "demo"]
    return sources


def load_profile_config() -> dict[str, Any]:
    data = load_yaml(CONFIG_DIR / "profile.yaml")
    return data


def sync_sources_to_db(db: Session) -> int:
    """将 sources.yaml 的信息源同步到数据库（不覆盖运行状态字段）。"""
    sources = load_sources_config()
    count = 0
    for item in sources:
        source_id = item.get("id")
        if not source_id:
            continue
        upsert_source(
            db,
            source_id,
            {
                "name": item.get("name", ""),
                "enabled": item.get("enabled", True),
                "type": item.get("type", "html"),
                "url": item.get("url", ""),
                "interval": item.get("interval", 60),
                "category": item.get("category", "校招"),
                "config": item.get("config", {}),
            },
        )
        count += 1
    return count


def ensure_profile_seeded(db: Session) -> None:
    """若画像为空，则从 profile.yaml 初始化。"""
    profile = repository.get_profile(db)
    cfg = load_profile_config()
    if not any([profile.degree, profile.majors, profile.target_companies, profile.target_positions, profile.locations]):
        repository.update_profile(
            db,
            profile,
            {
                "degree": cfg.get("degree", []),
                "majors": cfg.get("majors", []),
                "target_companies": cfg.get("target_companies", []),
                "target_positions": cfg.get("target_positions", []),
                "locations": cfg.get("locations", []),
            },
        )
