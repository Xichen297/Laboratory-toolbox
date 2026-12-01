"""爬虫编排服务：单个信息源失败不影响整体。"""
from __future__ import annotations

from datetime import datetime

from loguru import logger
from sqlalchemy.orm import Session

from backend.database import repository
from backend.database.repository import (
    create_event,
    create_job,
    get_profile,
    get_sources,
    merge_job_source,
    update_source_status,
)
from backend.services import dedup_service, matcher_service, parser_service
from crawler.base import SourceConfig
from crawler.factory import create_source
from dedup.hash_dedup import event_dedup_key, job_dedup_key
from parser.schemas import RawEvent, RawJob

crawler_log = logger.bind(crawler=True)


def _profile_to_dict(profile) -> dict:
    return {
        "degree": profile.degree or [],
        "majors": profile.majors or [],
        "target_companies": profile.target_companies or [],
        "target_positions": profile.target_positions or [],
        "locations": profile.locations or [],
    }


async def crawl_single_source(db: Session, source_row) -> dict:
    """抓取单个信息源，返回运行状态。"""
    result = {
        "source_id": source_row.id,
        "status": "success",
        "message": "",
        "new_count": 0,
        "timestamp": datetime.now(),
    }
    try:
        config = SourceConfig(
            id=source_row.id,
            name=source_row.name,
            enabled=source_row.enabled,
            type=source_row.type,
            url=source_row.url,
            interval=source_row.interval,
            category=source_row.category,
            config=source_row.config or {},
        )
        source = create_source(config)
        try:
            items = await source.fetch()
        finally:
            await source.close()

        profile = _profile_to_dict(get_profile(db))
        new_count = 0
        # 大批量源按批次提交，避免每条记录 fsync 一次
        bulk_mode = len(items) > 500
        batch_size = 200
        for index, item in enumerate(items, 1):
            if await _process_item(
                db, item, source_row, profile, commit=not bulk_mode
            ):
                new_count += 1
            if bulk_mode and index % batch_size == 0:
                db.commit()
        if bulk_mode:
            db.commit()

        result["new_count"] = new_count
        result["message"] = f"共 {len(items)} 条，新增 {new_count} 条"
        update_source_status(
            db, source_row.id, status="success", message=result["message"], new_count=new_count
        )
        crawler_log.info(f"[{source_row.id}] 抓取成功: {result['message']}")
    except Exception as exc:  # noqa: BLE001
        result["status"] = "failed"
        result["message"] = str(exc)[:200]
        update_source_status(db, source_row.id, status="failed", message=result["message"])
        crawler_log.error(f"[{source_row.id}] 抓取失败: {exc}")
    return result


async def _process_item(
    db: Session, item, source_row, profile: dict, *, commit: bool = True
) -> bool:
    """处理单条原始数据：解析 -> 去重 -> 匹配 -> 入库。返回是否新增。"""
    if isinstance(item, RawEvent):
        return _process_event(db, item, source_row)
    if isinstance(item, RawJob):
        return await _process_job(db, item, source_row, profile, commit=commit)
    return False


async def _process_job(
    db: Session, raw: RawJob, source_row, profile: dict, *, commit: bool = True
) -> bool:
    norm = await parser_service.parse_job(raw, default_category=source_row.category)

    # 有原文链接时以链接参与去重，避免同一企业多篇同批次招聘被错误合并
    dedup_payload = norm.get("original_url") or (
        f"{norm.get('description', '')}|{'|'.join(norm.get('position', []))}"
    )
    content_hash = job_dedup_key(norm["title"], norm["company"], dedup_payload)
    norm["content_hash"] = content_hash

    # 先去重：避免对已存在条目重复调用 LLM（节省费用/时延）
    existing = dedup_service.find_duplicate_job(
        db,
        content_hash=content_hash,
        original_url=norm.get("original_url", ""),
        title=norm.get("title", ""),
        company=norm.get("company", ""),
    )
    if existing:
        # 合并来源，不新增
        merge_job_source(
            db, existing, norm.get("original_url", ""), commit=commit
        )
        _enrich_existing_job(db, existing, norm, profile, commit=commit)
        return False

    # 新条目：LLM 增强（结构化源可关闭）-> 匹配评分 -> 入库
    if (source_row.config or {}).get("llm_enrich", True):
        norm = await parser_service.enrich_job(norm, raw)
    norm = matcher_service.compute_and_assign(norm, profile)

    create_job(db, norm, commit=commit)
    return True


def _enrich_existing_job(
    db: Session, existing, norm: dict, profile: dict, *, commit: bool = True
) -> None:
    """旧版本只存了列表标题，重新抓到详情后补齐字段。"""
    changed = False
    list_fields = {
        "locations": "locations",
        "degree": "degree",
        "majors": "majors",
        "requirements": "requirements",
    }
    for attr, key in list_fields.items():
        current = getattr(existing, attr, None) or []
        incoming = norm.get(key) or []
        if incoming and len(incoming) > len(current):
            setattr(existing, attr, incoming)
            changed = True

    current_details = list(getattr(existing, "position_details", None) or [])
    incoming_details = list(norm.get("position_details") or [])
    current_names = {str(d.get("name", "")) for d in current_details}
    new_details = [d for d in incoming_details if str(d.get("name", "")) not in current_names]
    if new_details:
        existing.position_details = current_details + new_details
        existing.position = list(
            dict.fromkeys(d.get("name", "") for d in existing.position_details if d.get("name"))
        )
        changed = True

    if norm.get("company") and norm["company"] != getattr(existing, "company", ""):
        existing.company = norm["company"]
        changed = True
    if norm.get("description") and not getattr(existing, "description", ""):
        existing.description = norm["description"]
        changed = True
    if norm.get("salary") and not getattr(existing, "salary", ""):
        existing.salary = norm["salary"]
        changed = True
    if norm.get("application_url") and not getattr(existing, "application_url", ""):
        existing.application_url = norm["application_url"]
        changed = True
    if norm.get("deadline") and not existing.deadline:
        existing.deadline = norm["deadline"]
        changed = True

    if changed:
        score, reasons = matcher_service.match_job(
            {
                "company": existing.company,
                "position": existing.position or [],
                "category": existing.category or [],
                "majors": existing.majors or [],
                "degree": existing.degree or [],
                "locations": existing.locations or [],
                "description": existing.description or "",
            },
            profile,
        )
        existing.match_score = score
        existing.match_reasons = reasons
        if commit:
            db.commit()
        else:
            db.flush()


def _process_event(db: Session, raw: RawEvent, source_row) -> bool:
    norm = parser_service.parse_event(raw)

    content_hash = event_dedup_key(
        norm["title"], norm["company"], norm.get("location", ""), str(norm.get("start_time", ""))
    )
    norm["content_hash"] = content_hash

    existing = repository.get_event_by_hash(db, content_hash)
    if existing:
        return False

    create_event(db, norm)
    return True


async def crawl_all_sources(db: Session, source_id: str | None = None) -> list[dict]:
    """抓取所有启用的信息源（或指定单个）。"""
    if source_id:
        source = repository.get_source_by_id(db, source_id)
        if source is None:
            return []
        sources = [source]
    else:
        sources = get_sources(db, enabled_only=True)

    results = []
    for source_row in sources:
        result = await crawl_single_source(db, source_row)
        results.append(result)
    return results
