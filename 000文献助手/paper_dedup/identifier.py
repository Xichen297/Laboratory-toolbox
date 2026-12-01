# =========================
# 标识符提取与规范化
# =========================
# DOI / arXiv / OpenReview 等标识符的规范化 + 从来源记录中提取。
#
# 规范化目标（同一标识符的不同写法必须统一）:
#   DOI:  https://doi.org/10.1234/ABC  ==  doi:10.1234/ABC  ==  10.1234/abc
#   arXiv: https://arxiv.org/abs/2405.12345  ==  arXiv:2405.12345  ==  2405.12345
#   (版本号 vN 去掉，版本信息单独存 paper_records.version)
# =========================

from __future__ import annotations

import re
import urllib.parse

from .models import PaperIdentifier
from .normalizer import strip_arxiv_version

# arXiv id 形如 2405.12345（或带 vN）
_ARXIV_ID_RE = re.compile(r"(\d{4}\.\d{4,5})(?:v(\d+))?", re.IGNORECASE)
_ARXIV_URL_RE = re.compile(
    r"arxiv\.org/(?:abs|pdf)/([\w.\-]+)", re.IGNORECASE
)
_DOI_RE = re.compile(r"(10\.\d{4,9}/[^\s]+)")


def normalize_doi(raw: str) -> str:
    """
    DOI 规范化，各种写法统一为 "10.xxxx/yyyy"：
        "https://doi.org/10.1234/ABC"  -> "10.1234/abc"
        "doi:10.1234/ABC"              -> "10.1234/abc"
        "10.1234/abc"                  -> "10.1234/abc"
    """
    if not raw:
        return ""

    s = raw.strip()
    # 去掉 URL 前缀 / "doi:" 前缀
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)

    m = _DOI_RE.search(s)
    if not m:
        return ""

    # 去掉尾部多余标点，统一小写
    return m.group(1).rstrip(".,;").lower()


def parse_arxiv(raw: str):
    """
    解析 arXiv id，返回 (base_id, version)：
        "2405.12345"        -> ("2405.12345", "")
        "2405.12345v2"      -> ("2405.12345", "2")
        "arXiv:2405.12345"  -> ("2405.12345", "")
        "https://arxiv.org/abs/2405.12345v1" -> ("2405.12345", "1")
    无法解析返回 (None, None)
    """
    if not raw:
        return None, None

    s = raw.strip()
    m = _ARXIV_URL_RE.search(s)
    if m:
        candidate = m.group(1)
    else:
        candidate = s

    m = _ARXIV_ID_RE.search(candidate)
    if not m:
        return None, None

    base, version = m.group(1), m.group(2) or ""
    return base, version


def extract_openreview_id(url: str) -> str:
    """从 OpenReview URL 提取 forum id（形如 abc123...），提取不到返回空串"""
    if not url:
        return ""
    m = re.search(r"[?&]id=([\w\-]+)", url)
    if m:
        return m.group(1)
    m = re.search(r"openreview\.net/forum\?id=([\w\-]+)", url)
    return m.group(1) if m else ""


def extract_identifiers(record) -> list:
    """
    从一条来源记录中提取全部可识别标识符，返回 PaperIdentifier 列表。
    返回的 identifier 均为规范化值（arxiv 已去版本号）。
    """
    identifiers = []

    # ---- arXiv ----
    # URL 仅在明确指向 arxiv.org 时才参与 arXiv 识别，避免误匹配其他数字串
    candidates = [record.arxiv_id]
    if record.url and "arxiv.org" in record.url.lower():
        candidates.append(record.url)
    for raw in candidates:
        base, version = parse_arxiv(raw)
        if base:
            identifiers.append(PaperIdentifier("arxiv", base))
            break

    # ---- DOI ----
    candidates = [record.doi]
    if record.url:
        candidates.append(record.url)
    for raw in candidates:
        doi = normalize_doi(raw)
        if doi:
            identifiers.append(PaperIdentifier("doi", doi))
            break

    # ---- OpenReview ----
    if record.url:
        forum_id = extract_openreview_id(record.url)
        if forum_id:
            identifiers.append(PaperIdentifier("openreview", forum_id))

    # ---- 其他来源自身的 source_id（作为 source 类型标识符）----
    if record.source_id and record.source not in ("arxiv", "doi", "openreview"):
        # 非 arxiv/doi 来源，用 (source, source_id) 构成去重键
        identifiers.append(PaperIdentifier(record.source, record.source_id))

    return identifiers


def canonical_arxiv(arxiv_id: str) -> str:
    """兼容入口：arxiv id -> 去版本号的规范化值"""
    base, _ = parse_arxiv(arxiv_id)
    return base or strip_arxiv_version(arxiv_id)
