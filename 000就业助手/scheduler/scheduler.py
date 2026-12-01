"""定时任务调度：基于 APScheduler。"""
from __future__ import annotations

import asyncio
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from backend.database.database import SessionLocal
from backend.services import crawler_service

scheduler_log = logger.bind(scheduler=True)

_scheduler: AsyncIOScheduler | None = None


async def run_crawl_job() -> None:
    """定时抓取任务（供 APScheduler 调用）。"""
    scheduler_log.info("定时抓取任务开始")
    db = SessionLocal()
    try:
        results = await crawler_service.crawl_all_sources(db)
        for r in results:
            scheduler_log.info(f"[{r['source_id']}] {r['status']}: {r['message']}")
    except Exception as exc:  # noqa: BLE001
        scheduler_log.error(f"定时抓取任务异常: {exc}")
    finally:
        db.close()
    scheduler_log.info("定时抓取任务结束")


def start_scheduler(interval_minutes: int = 30, daily_hour: int = 8) -> AsyncIOScheduler:
    """启动调度器。默认每 30 分钟一次，并每天早上 8 点一次。"""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")

    # 每 N 分钟抓取
    _scheduler.add_job(
        run_crawl_job,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id="crawl_interval",
        replace_existing=True,
        max_instances=1,
    )
    # 每天指定时间抓取
    _scheduler.add_job(
        run_crawl_job,
        trigger=CronTrigger(hour=daily_hour, minute=0),
        id="crawl_daily",
        replace_existing=True,
        max_instances=1,
    )

    _scheduler.start()
    scheduler_log.info(f"调度器已启动：每 {interval_minutes} 分钟 + 每天 {daily_hour}:00")
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def get_scheduler() -> AsyncIOScheduler | None:
    return _scheduler
