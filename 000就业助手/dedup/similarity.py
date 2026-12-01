"""模糊相似度去重：基于 RapidFuzz 的标题/公司相似度。"""
from __future__ import annotations

from rapidfuzz import fuzz


def title_similarity(a: str, b: str) -> float:
    """标题相似度（0-100）。"""
    if not a or not b:
        return 0.0
    return fuzz.token_set_ratio(a, b)


def company_similarity(a: str, b: str) -> float:
    return fuzz.ratio(a, b) if a and b else 0.0


def is_duplicate(
    *,
    title_a: str,
    title_b: str,
    company_a: str = "",
    company_b: str = "",
    title_threshold: float = 85.0,
    company_threshold: float = 80.0,
) -> bool:
    """判断两条信息是否为重复。

    规则：标题相似且（公司为空 或 公司相似）即视为重复。
    """
    t = title_similarity(title_a, title_b)
    if t < title_threshold:
        return False
    if company_a and company_b:
        c = company_similarity(company_a, company_b)
        return c >= company_threshold
    return True
