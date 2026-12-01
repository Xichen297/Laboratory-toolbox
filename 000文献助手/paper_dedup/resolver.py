# =========================
# 论文去重主流程（分层匹配）
# =========================
# Level 1: Identifier 精确匹配（DOI/arXiv/OpenReview，命中即 1.0 短路）
# Level 2: Title 归一化精确 / 相似度候选
# Level 3: Title + Author
# Level 4: + Abstract Embedding 语义相似度
# Level 5: LLM Verification（仅 0.75~0.90 疑难区间）
# 否则: 创建新 Paper Entity
#
# 每次匹配记录: incoming -> candidates -> scores -> decision -> method
# =========================

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import yaml

from .author_matcher import author_similarity
from .embedding_matcher import make_embedding_provider
from .identifier import extract_identifiers, parse_arxiv
from .llm_verifier import make_llm_verifier
from .models import MatchResult, PaperRecord
from .normalizer import normalize_title
from .repository import Repository
from .scorer import compute_score, extract_year, year_similarity
from .title_matcher import TitleMatcher

logger = logging.getLogger("paper_dedup.resolver")

DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_config(path=None):
    """加载 config.yaml（PyYAML），path 为空用模块自带默认配置"""
    path = path or DEFAULT_CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _parse_authors(authors_field):
    """数据库 authors 字段（JSON 数组字符串 或 空）-> 作者名列表"""
    if not authors_field:
        return []
    try:
        data = json.loads(authors_field)
        return data if isinstance(data, list) else [str(data)]
    except (json.JSONDecodeError, ValueError):
        return [authors_field]


def _record_view(record_row):
    """数据库记录行 -> 比较用 dict（title/authors 列表/abstract/year/venue）"""
    return {
        "title": record_row.get("title", ""),
        "authors": _parse_authors(record_row.get("authors", "")),
        "abstract": record_row.get("abstract", ""),
        "year": record_row.get("published_at", "")[:4]
        if record_row.get("published_at") else "",
        "venue": record_row.get("venue", ""),
        "paper_id": record_row.get("paper_id", ""),
        "arxiv_id": record_row.get("arxiv_id", ""),
        "version": record_row.get("version", ""),
    }


class Resolver:
    """论文去重入口：resolve(record) / resolve_batch(records)"""

    def __init__(
        self,
        config=None,
        repo=None,
        embedding_provider=None,
        llm_verifier=None,
    ):
        """
        config:  配置 dict（默认加载模块 config.yaml）
        repo:    持久层（默认用 config.database.path 建库）
        依赖注入便于测试：embedding_provider / llm_verifier 可传 fake
        """
        self.config = config if config is not None else load_config()

        db_path = self.config.get("database", {}).get("path", "papers_dedup.db")
        # 相对路径以模块所在目录为基准
        if not os.path.isabs(db_path):
            db_path = os.path.join(os.path.dirname(__file__), db_path)
        self.repo = repo or Repository(db_path)

        dedup_cfg = self.config.get("dedup", {})
        self.weights = dedup_cfg.get("weights", {})
        thresholds = dedup_cfg.get("thresholds", {})
        self.auto_merge_threshold = thresholds.get("auto_merge", 0.90)
        self.llm_verify_threshold = thresholds.get("llm_verify", 0.75)
        self.title_candidate_threshold = thresholds.get("title_candidate", 0.50)
        self.candidate_limit = dedup_cfg.get("candidate_limit", 20)

        self.title_matcher = TitleMatcher(
            dedup_cfg.get("title_sim", None)
        )
        self.embedding_provider = embedding_provider or make_embedding_provider(self.config)
        self.llm_verifier = llm_verifier if llm_verifier is not None else make_llm_verifier(self.config)
        self._merger = None

    @property
    def merger(self):
        """合并/拆分工具（懒创建，复用同一持久层）"""
        if self._merger is None:
            from .merger import Merger

            self._merger = Merger(self.repo)
        return self._merger

    # =========================
    # 主入口
    # =========================

    def resolve(self, record: PaperRecord) -> MatchResult:
        """把一条来源记录归并到已有实体或新建实体，返回完整 MatchResult"""
        print(f"\n[Resolver] Incoming: {record.title}")

        # ---- Level 1: Identifier 精确匹配 ----
        identifiers = extract_identifiers(record)
        target_paper = None
        for ident in identifiers:
            found = self.repo.find_by_identifier(ident.identifier_type, ident.identifier)
            if found:
                if target_paper is None:
                    target_paper = found
                elif found != target_paper:
                    # 多个标识符命中不同实体：以首个为准，其余标识符绑定到主目标
                    logger.info(
                        "identifier 冲突 %s=%s -> %s / %s，以 %s 为准",
                        ident.identifier_type, ident.identifier, found, target_paper, target_paper,
                    )
        if target_paper:
            return self._attach(
                record, target_paper, identifiers,
                method="identifier_exact", confidence=1.0,
                reason=f"identifier 精确匹配",
                details={i.identifier_type: i.identifier for i in identifiers},
            )

        # ---- Level 2~4: 候选筛选 + 综合评分 ----
        candidates = self._find_candidates(record)
        if not candidates:
            return self._create_new(record, identifiers, best_score=0.0)

        best = None
        for candidate in candidates:
            sims = self._compute_similarities(record, candidate)
            score, used_weights = compute_score(sims, self.weights)
            print(
                f"    Candidate {candidate['paper_id']} score={score:.2f} "
                f"title={sims['title']} author={sims['author']} "
                f"abstract={sims['abstract']} year={sims['year']}"
            )
            if best is None or score > best["score"]:
                best = {
                    "paper_id": candidate["paper_id"],
                    "score": score,
                    "sims": sims,
                    "used": used_weights,
                    "view": candidate,
                }

        # ---- Level 5: LLM Verification（仅疑难区间）----
        if best["score"] >= self.auto_merge_threshold:
            return self._attach(
                record, best["paper_id"], identifiers,
                method="weighted_score", confidence=best["score"],
                reason={k: v for k, v in best["sims"].items() if v is not None},
                details={k: v for k, v in best["sims"].items() if v is not None},
            )

        if best["score"] >= self.llm_verify_threshold and self.llm_verifier is not None:
            print(f"    LLM verification: {record.title} vs {best['view']['title']}")
            llm_result = self.llm_verifier.verify(
                self._record_to_llm_view(record),
                self._record_to_llm_view(best["view"]),
            )
            if llm_result and llm_result.get("same_paper"):
                confidence = max(best["score"], llm_result.get("confidence", 0.0))
                print(f"    LLM 判定: same (confidence={confidence:.2f})")
                return self._attach(
                    record, best["paper_id"], identifiers,
                    method="llm_verified", confidence=confidence,
                    reason=llm_result.get("reason", "LLM 判定为同一论文"),
                    details={k: v for k, v in best["sims"].items() if v is not None},
                )
            print("    LLM 判定: different")

        return self._create_new(record, identifiers, best_score=best["score"])

    def resolve_batch(self, records):
        """批量去重，返回与输入顺序一致的 MatchResult 列表"""
        results = []
        for record in records:
            results.append(self.resolve(record))
        return results

    # =========================
    # 内部实现
    # =========================

    def _find_candidates(self, record):
        """
        候选生成：
            1. title_norm 精确命中 -> 直接候选
            2. 全库最新记录标题相似度 >= title_candidate 阈值 -> 候选（取 top N）
        """
        title_norm = normalize_title(record.title)
        if not title_norm:
            return []

        exact_ids = set(self.repo.find_by_title_norm(title_norm))
        all_records = self.repo.get_all_latest_records()

        # 全库标题作为 TF-IDF 语料，只 fit 一次（全库逐条比对性能关键）
        self.title_matcher.set_corpus([r.get("title", "") for r in all_records])

        scored = []
        for row in all_records:
            if row["paper_id"] in exact_ids:
                scored.append((1.0, row))
                continue
            sim = self.title_matcher.similarity(record.title, row.get("title", ""))
            if sim is not None and sim >= self.title_candidate_threshold:
                scored.append((sim, row))

        # 按标题相似度降序，取 top N
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[: self.candidate_limit]

        candidates = []
        for _, row in top:
            view = _record_view(row)
            view["title_similarity"] = self.title_matcher.similarity(
                record.title, row.get("title", "")
            )
            candidates.append(view)
        return candidates

    def _compute_similarities(self, record, candidate_view):
        """计算四个分项相似度（缺失字段返回 None，由 scorer 归一化）"""
        sims = {}

        sims["title"] = self.title_matcher.similarity(
            record.title, candidate_view.get("title", "")
        )

        sims["author"] = author_similarity(
            record.authors or [], candidate_view.get("authors") or []
        )

        if record.abstract and candidate_view.get("abstract"):
            sims["abstract"] = self.embedding_provider.similarity(
                record.abstract, candidate_view["abstract"]
            )
        else:
            sims["abstract"] = None

        sims["year"] = year_similarity(
            extract_year(record.year),
            extract_year(candidate_view.get("year", "")),
        )

        return sims

    def _record_to_llm_view(self, view):
        """PaperRecord 或候选比较视图 -> LLM 输入 dict"""
        if hasattr(view, "get"):
            return {
                "title": view.get("title", ""),
                "authors": view.get("authors", []),
                "abstract": view.get("abstract", ""),
                "year": view.get("year", ""),
                "venue": view.get("venue", ""),
            }
        return {
            "title": view.title,
            "authors": view.authors or [],
            "abstract": view.abstract,
            "year": view.year,
            "venue": view.venue,
        }

    def _attach(self, record, paper_id, identifiers, method, confidence, reason, details):
        """归并：记录挂到已有实体，并按正式发表版优先重算 canonical"""
        record_id = self.repo.insert_record(record, paper_id)
        self.repo.add_identifiers(paper_id, identifiers)
        self.repo.touch_paper(paper_id)
        self.merger.canonicalize(paper_id)

        version = self._arxiv_version(record)
        result = MatchResult(
            matched=True,
            paper_id=paper_id,
            confidence=confidence,
            reason=reason,
            method=method,
            details=details,
            version=version,
        )
        print(f"    Decision: MERGE -> {paper_id} ({method}, confidence={confidence:.2f})")
        return result

    def _create_new(self, record, identifiers, best_score):
        """新建实体"""
        paper_id = self.repo.next_paper_id()
        self.repo.create_paper(
            paper_id,
            title=record.title,
            authors=", ".join(record.authors or []),
            abstract=record.abstract,
            venue=record.venue,
            doi=record.doi,
        )
        self.repo.insert_record(record, paper_id)
        self.repo.add_identifiers(paper_id, identifiers)

        version = self._arxiv_version(record)
        result = MatchResult(
            matched=False,
            paper_id=paper_id,
            confidence=best_score,
            reason="未匹配到已有实体",
            method="new_entity",
            details={},
            version=version,
        )
        print(f"    Decision: NEW -> {paper_id}")
        return result

    @staticmethod
    def _arxiv_version(record):
        """提取 arXiv 版本号（如 v2 -> "2"），非 arxiv 来源返回 None"""
        if record.arxiv_id:
            base, version = parse_arxiv(record.arxiv_id)
            return version or None
        return None
