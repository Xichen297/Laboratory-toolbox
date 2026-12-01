# =========================
# 合并 / 拆分（可撤销）
# =========================
# merge_papers(a, b):  把 b 的 records/identifiers 迁移到 a，重算 canonical，
#                      记录 merge_history（支持撤销）
# split_record(record): 把误合并的记录拆回原实体（从 merge_history 恢复）
# =========================

from __future__ import annotations

import json
import logging

from .repository import Repository

logger = logging.getLogger("paper_dedup.merger")

# 视为"正式发表版本"的来源（非预印本）
_PUBLISHED_SOURCES = {
    "doi", "ieee", "acm", "springer", "elsevier", "neurips", "icml",
    "iclr", "cvpr", "acl", "emnlp", "openreview", "journal",
}


def _parse_authors(authors_field):
    """数据库 authors 字段 -> 作者名列表"""
    if not authors_field:
        return []
    try:
        data = json.loads(authors_field)
        return data if isinstance(data, list) else [str(data)]
    except (json.JSONDecodeError, ValueError):
        return [authors_field]


class Merger:
    """论文实体合并 / 拆分"""

    def __init__(self, repo: Repository):
        self.repo = repo

    # =========================
    # 合并
    # =========================

    def merge_papers(self, paper_a, paper_b, reason="", confidence=1.0):
        """
        把 paper_b 并入 paper_a（paper_a 保留），返回目标 paper_id。

        说明:
            - 所有 records/identifiers 迁移到 paper_a
            - 写 merge_history（source=paper_b, target=paper_a），支持 split 撤销
            - 重算 paper_a 的 canonical 元数据
        """
        if paper_a == paper_b:
            return paper_a

        moved_records = self.repo.move_records(paper_b, paper_a)
        moved_identifiers = self.repo.move_identifiers(paper_b, paper_a)
        self.repo.log_merge(
            source_paper_id=paper_b,
            target_paper_id=paper_a,
            reason=reason,
            confidence=confidence,
        )
        self.canonicalize(paper_a)
        logger.info(
            "merge %s -> %s (records=%d, identifiers=%d)",
            paper_b, paper_a, moved_records, moved_identifiers,
        )
        print(f"[Merger] merge {paper_b} -> {paper_a} (records={moved_records})")
        return paper_a

    # =========================
    # 拆分（撤销合并）
    # =========================

    def split_record(self, record_id):
        """
        把一条记录拆回合并前的源实体，返回恢复后的 paper_id。

        逻辑:
            1. 查该记录当前所属实体 target
            2. 在 merge_history 中找最近的 (source -> target) 合并记录
            3. 把记录移回 source；source 实体若已删除则用记录数据重建
            4. 重新 canonicalize 两个实体
        """
        record = self.repo.get_record(record_id)
        if not record:
            raise ValueError(f"record 不存在: {record_id}")

        current_paper = record["paper_id"]
        history = self.repo.get_merge_history(paper_id=current_paper)

        # 找最近一次以 current 为目标的合并
        merge = None
        for h in history:
            if h["target_paper_id"] == current_paper:
                merge = h
                break
        if merge is None:
            logger.info("record %s 没有可撤销的合并历史，跳过", record_id)
            return current_paper

        source_paper = merge["source_paper_id"]

        # 源实体不存在则重建（用记录自身数据）
        if not self.repo.get_paper(source_paper):
            self.repo.create_paper(
                source_paper,
                title=record["title"],
                authors=", ".join(_parse_authors(record["authors"])),
                abstract=record["abstract"],
                venue=record["venue"],
                doi=record["doi"],
            )

        # 移回源实体
        self.repo.move_record(record_id, source_paper)
        self.canonicalize(source_paper)
        self.canonicalize(current_paper)

        # 记录拆分动作（source=当前, target=源，供追溯）
        self.repo.log_merge(
            source_paper_id=current_paper,
            target_paper_id=source_paper,
            reason=f"split_record({record_id})",
            confidence=0.0,
        )
        print(f"[Merger] split record {record_id} -> {source_paper}")
        return source_paper

    # =========================
    # Canonical 元数据
    # =========================

    def canonicalize(self, paper_id):
        """
        选择 canonical 元数据，规则（规格十四）:
            title:   正式发表版本 > 最新 arXiv 版本 > 最早版本
            authors: 优先正式发表版本
            abstract: 最新版本
            venue/doi: 正式发表版本
        旧版本记录全部保留，只更新实体表。
        每次归并后由 merge_papers / resolver._attach 调用。
        """
        records = self.repo.get_paper_records(paper_id)
        if not records:
            return

        def is_published(rec):
            source = rec.get("source", "").lower()
            venue = (rec.get("venue") or "").lower()
            return source in _PUBLISHED_SOURCES or bool(venue and venue != "arxiv")

        published = [r for r in records if is_published(r)]

        # 版本排序：有 version 按 version 数字，否则按 record_id（时间序）
        def version_key(rec):
            v = rec.get("version") or ""
            if v.isdigit():
                return (1, int(v))
            return (0, rec.get("record_id", 0))

        published.sort(key=version_key)
        arxiv_records = [r for r in records if not is_published(r)]
        arxiv_records.sort(key=version_key)

        # title: 正式发表版(最新) > 最新 arXiv > 最早记录
        if published:
            canonical_title = published[-1]["title"]
        elif arxiv_records:
            canonical_title = arxiv_records[-1]["title"]
        else:
            canonical_title = records[-1]["title"]

        # authors: 正式发表版 > 最新 arXiv
        if published:
            authors_src = published[-1]["authors"]
        elif arxiv_records:
            authors_src = arxiv_records[-1]["authors"]
        else:
            authors_src = records[-1]["authors"]
        canonical_authors = ", ".join(_parse_authors(authors_src))

        # abstract: 最新版本（时间序最后）
        newest = max(records, key=lambda r: r.get("record_id", 0))
        canonical_abstract = newest["abstract"]

        # venue/doi: 正式发表版（最新）
        if published:
            canonical_venue = published[-1]["venue"]
            canonical_doi = published[-1]["doi"]
        else:
            canonical_venue = ""
            canonical_doi = ""

        self.repo.update_canonical(
            paper_id,
            canonical_title,
            canonical_authors,
            canonical_abstract,
            canonical_venue,
            canonical_doi,
        )
        return {
            "paper_id": paper_id,
            "canonical_title": canonical_title,
            "canonical_authors": canonical_authors,
            "canonical_abstract": canonical_abstract,
            "canonical_venue": canonical_venue,
            "canonical_doi": canonical_doi,
        }
