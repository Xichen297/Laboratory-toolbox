"""个人画像匹配评分（规则评分版）。

评分规则：
- 目标公司 +30
- 目标岗位 +30
- 专业匹配 +20
- 学历匹配 +10
- 地点匹配 +10
总分 0-100。
"""
from __future__ import annotations

from typing import Any

from rapidfuzz import fuzz

# 权重
W_COMPANY = 30
W_POSITION = 30
W_MAJOR = 20
W_DEGREE = 10
W_LOCATION = 10


def _contains_any(text: str, keywords: list[str], *, fuzzy: bool = True) -> bool:
    """text 是否包含任意 keyword（支持子串与模糊匹配）。"""
    if not keywords:
        return False
    text_l = (text or "").strip().lower()
    if not text_l:
        return False
    for kw in keywords:
        if not kw:
            continue
        kw_l = kw.strip().lower()
        if not kw_l:
            continue
        if kw_l in text_l:
            return True
        if fuzzy and len(kw_l) >= 2 and fuzz.partial_ratio(kw_l, text_l) >= 90:
            return True
    return False


def _list_to_text(values: list[str]) -> str:
    return " ".join(values) if values else ""


def match_job(job: dict[str, Any], profile: dict[str, Any]) -> tuple[float, list[str]]:
    """对单个 Job 计算匹配度。job 为字典（含 company/position/category/majors/degree/locations）。"""
    score = 0.0
    reasons: list[str] = []

    target_companies = profile.get("target_companies", []) or []
    target_positions = profile.get("target_positions", []) or []
    majors = profile.get("majors", []) or []
    degrees = profile.get("degree", []) or []
    locations = profile.get("locations", []) or []

    # 公司
    company = job.get("company", "") or ""
    if company and _contains_any(company, target_companies):
        score += W_COMPANY
        reasons.append("目标企业")

    # 岗位/方向
    position_text = _list_to_text(job.get("position", [])) + " " + _list_to_text(job.get("category", []))
    if position_text and _contains_any(position_text, target_positions):
        score += W_POSITION
        reasons.append("岗位方向高度匹配")

    # 专业
    majors_text = _list_to_text(job.get("majors", [])) + " " + job.get("description", "")
    if majors_text and _contains_any(majors_text, majors):
        score += W_MAJOR
        reasons.append("专业匹配")

    # 学历
    degree_text = _list_to_text(job.get("degree", [])) + " " + job.get("description", "")
    if degree_text and _contains_any(degree_text, degrees):
        score += W_DEGREE
        reasons.append("学历符合")

    # 地点
    loc_text = _list_to_text(job.get("locations", [])) + " " + job.get("description", "")
    if loc_text and _contains_any(loc_text, locations):
        score += W_LOCATION
        reasons.append("地点匹配")

    return round(score, 1), reasons


def compute_and_assign(job_dict: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """计算匹配度并写回 job 字典。"""
    score, reasons = match_job(job_dict, profile)
    job_dict["match_score"] = score
    job_dict["match_reasons"] = reasons
    return job_dict
