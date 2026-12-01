# =========================
# 数据模型
# =========================
# 两层结构:
#   PaperEntity  论文的"逻辑实体"（内部 paper_id = PAPER-000001）
#   PaperRecord  该论文在某个平台上的具体来源记录（arXiv v1/v2、会议版、DOI...）
# =========================

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class PaperRecord:
    """
    一条来自 RSS / API / 抓取的论文来源记录（输入模型，不是最终论文）。

    字段说明：
        source:     来源平台名，如 "arxiv" / "openreview" / "neurips" / "doi" / "github"
        source_id:  该平台内的唯一 ID（arxiv 的 2405.12345v2、openreview 的 forum id）
        version:    版本号（arXiv v2 -> "2"），无版本置空
        raw_metadata: 原始数据整体保留（JSON 序列化入库），不丢失信息
    """

    source: str
    source_id: str
    title: str = ""
    authors: list = field(default_factory=list)     # 作者名列表 ["Yong Zhang", ...]
    abstract: str = ""
    url: str = ""
    published_at: str = ""                          # ISO 时间或空
    updated_at: str = ""
    venue: str = ""
    doi: str = ""
    arxiv_id: str = ""                              # 含版本号的原始 arxiv id（如 2405.12345v2）
    version: str = ""
    raw_metadata: dict = field(default_factory=dict)

    @property
    def year(self) -> str:
        """从 published_at / raw_metadata 提取年份，找不到返回空串"""
        if self.published_at and len(self.published_at) >= 4:
            return self.published_at[:4]
        meta_year = (self.raw_metadata or {}).get("year")
        return str(meta_year) if meta_year else ""


@dataclass
class PaperIdentifier:
    """论文标识符（DOI / arXiv ID / OpenReview ID / ...）"""

    identifier_type: str     # "arxiv" / "doi" / "openreview" / ...
    identifier: str          # 规范化后的值
    paper_id: str = ""


@dataclass
class PaperEntity:
    """论文逻辑实体（canonical 元数据）"""

    paper_id: str            # PAPER-000001
    canonical_title: str = ""
    canonical_authors: str = ""
    canonical_abstract: str = ""


@dataclass
class MatchResult:
    """
    匹配结果（不是 bool，带完整解释信息，供前端展示"为什么是同一篇"）。

    字段说明：
        matched:     是否归并到已有实体
        paper_id:    归并目标（matched=False 时为新建的 paper_id）
        confidence:  置信度
        method:      命中方法: identifier_exact / weighted_score / llm_verified / new_entity
        reason:      人类可读原因
        details:     各分项相似度 {"title_similarity": 0.91, ...}
    """

    matched: bool
    paper_id: Optional[str]
    confidence: float
    reason: str
    method: str
    details: dict = field(default_factory=dict)
    version: Optional[str] = None                    # arXiv v1/v2 的版本号（有则填）
