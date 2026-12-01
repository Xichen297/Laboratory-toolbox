"""解析服务：RawJob/RawEvent -> 归一化字典，可选 LLM 增强。"""
from __future__ import annotations

from parser.llm_extractor import LLMExtractor
from parser.normalizer import normalize_event, normalize_job
from parser.schemas import RawEvent, RawJob

_llm_extractor = LLMExtractor()


async def parse_job(raw: RawJob, *, default_category: str = "校招") -> dict:
    """规则解析为归一化字典（不含 LLM；LLM 增强在 enrich_job 中按需进行）。"""
    return normalize_job(raw, default_category=default_category)


async def enrich_job(norm: dict, raw: RawJob) -> dict:
    """对新入库条目做 LLM 增强（仅补充空字段），失败自动回退。"""
    extraction = await _llm_extractor.extract(raw.raw_text or raw.description)
    if extraction:
        _merge_extraction(norm, extraction)
    return norm


def parse_event(raw: RawEvent) -> dict:
    return normalize_event(raw)


def _merge_extraction(norm: dict, ex) -> None:
    """将 LLM 提取结果合并到归一化结果，仅补充空字段。"""
    if not norm.get("company") and ex.company:
        norm["company"] = ex.company
    if ex.position:
        norm["position"] = ex.position
    if ex.type and norm.get("type") == "其他":
        norm["type"] = ex.type
    if ex.category:
        norm["category"] = ex.category
    if ex.locations and not norm.get("locations"):
        norm["locations"] = ex.locations
    if ex.degree and not norm.get("degree"):
        norm["degree"] = ex.degree
    if ex.majors and not norm.get("majors"):
        norm["majors"] = ex.majors
    if ex.requirements and not norm.get("requirements"):
        norm["requirements"] = ex.requirements
