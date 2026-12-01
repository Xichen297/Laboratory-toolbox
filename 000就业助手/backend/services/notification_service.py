"""通知服务：新岗位 / 高匹配岗位桌面通知。"""
from __future__ import annotations

from notification.desktop import notify


def notify_new_job(job: dict) -> bool:
    """新岗位通知。"""
    return notify("JobRadar 新岗位", f"{job.get('company', '')} {job.get('title', '')}")


def notify_high_match_job(job: dict) -> bool:
    """高匹配岗位通知。"""
    score = job.get("match_score", 0)
    return notify(
        "🔥 JobRadar 高匹配岗位",
        f"{job.get('company', '')} {job.get('title', '')}\n匹配度 {score}%",
    )
