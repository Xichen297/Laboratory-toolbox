# =========================
# 论文实体归一化与去重模块
# =========================
# 将"同一篇论文的不同来源/不同版本"归并到同一个内部 paper_id 下，
# 同时保留各来源和版本信息。
#
# 核心入口:
#   from paper_dedup import Resolver, PaperRecord
#   resolver = Resolver()
#   result = resolver.resolve(record)
# =========================

from .models import PaperEntity, PaperIdentifier, PaperRecord, MatchResult
from .resolver import Resolver
from .merger import Merger
from .normalizer import normalize_title, normalize_author

__all__ = [
    "Resolver",
    "Merger",
    "PaperRecord",
    "PaperEntity",
    "PaperIdentifier",
    "MatchResult",
    "normalize_title",
    "normalize_author",
]
