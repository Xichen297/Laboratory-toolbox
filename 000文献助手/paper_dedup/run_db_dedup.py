# =========================
# db/papers.db -> paper_dedup 去重接入脚本
# =========================
# 把主库 db/papers.db 的论文记录全量跑一遍实体归一化/去重：
#   - 每条记录 resolve 到去重库 paper_dedup/papers_dedup.db（跨批次累积实体）
#   - 同一论文的不同来源/版本记录归并到同一 PAPER-xxxxxx 实体
#   - 结果写回 db/papers.db 的 dedup_paper_id 列（幂等 ALTER TABLE）
#
# 接入位置：bash.py 中 get_papers() 之后、build_cite_and_ref() 之前调用。
# 多源爬取（arXiv/OpenReview/会议/DOI）入库后，同一论文会从不同来源进来，
# 先归一化再进入引用关系网构建，避免重复处理。
# =========================

from __future__ import annotations

import os
import re
import sqlite3
from collections import Counter, defaultdict

from .models import PaperRecord
from .resolver import Resolver, load_config

# 主库路径（相对本文件：paper_dedup/ 的上一级）
DB_PATH = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "db", "papers.db")
)

_ARXIV_URL_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v(\d+))?")


def _split_authors(authors_text):
    """逗号分隔的作者字符串 -> 作者名列表（保持与 main.py 写入格式一致）"""
    return [a.strip() for a in (authors_text or "").split(",") if a.strip()]


def _parse_arxiv(url, arxiv_id):
    """从 arxiv_url 提取 (去版本ID, version)；URL 解析失败退回 arxiv_id 字段"""
    if url:
        m = _ARXIV_URL_RE.search(url)
        if m:
            return m.group(1), m.group(2)
    return arxiv_id, None


def _load_paper_records(db_path):
    """
    读主库全部论文 -> [(db_id, PaperRecord)]。
    目前主库只有 arXiv 来源；未来多源时按来源分别构造记录即可。
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, arxiv_id, title, authors, published, abstract, "
        "arxiv_url, pdf_url, keyword FROM papers ORDER BY id"
    ).fetchall()
    conn.close()

    records = []
    for r in rows:
        base, version = _parse_arxiv(r["arxiv_url"], r["arxiv_id"])
        records.append(
            (
                r["id"],
                PaperRecord(
                    source="arxiv",
                    source_id=base,  # 去版本，与主库 arxiv_id 一致
                    arxiv_id=base,
                    version=version,
                    title=r["title"] or "",
                    authors=_split_authors(r["authors"]),
                    abstract=r["abstract"] or "",
                    published_at=r["published"] or "",
                    url=r["arxiv_url"] or "",
                ),
            )
        )
    return records


def func(db_path=None, config=None):
    """全库去重入口：读主库 -> 逐条 resolve -> 写回 dedup_paper_id -> 打印报告"""
    db_path = db_path or DB_PATH
    if not os.path.exists(db_path):
        print(f"[dedup] 未找到主库 {db_path}，跳过")
        return

    items = _load_paper_records(db_path)
    if not items:
        print("[dedup] 主库为空，跳过")
        return

    config = config if config is not None else load_config()
    resolver = Resolver(config=config)

    # 幂等添加写回列（已存在则跳过）
    conn = sqlite3.connect(db_path)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(papers)")]
    if "dedup_paper_id" not in cols:
        conn.execute("ALTER TABLE papers ADD COLUMN dedup_paper_id TEXT")
        conn.commit()
        print("[dedup] 已在 papers 表添加 dedup_paper_id 列")

    print(f"[dedup] 主库 {len(items)} 篇论文，开始实体归一化...")
    mapping = {}  # db_id -> paper_id
    for db_id, record in items:
        result = resolver.resolve(record)
        mapping[db_id] = result.paper_id
        conn.execute(
            "UPDATE papers SET dedup_paper_id=? WHERE id=?", (result.paper_id, db_id)
        )
    conn.commit()
    conn.close()

    # ---- 报告 ----
    groups = defaultdict(list)
    title_by_id = {db_id: rec.title for db_id, rec in items}
    for db_id, paper_id in mapping.items():
        groups[paper_id].append(db_id)

    dup_groups = {p: ids for p, ids in groups.items() if len(ids) > 1}
    print(f"[dedup] 完成：新建实体 {len(groups)} 个")
    print(f"[dedup] 重复分组（同一论文多个来源记录归并到同一实体）: {len(dup_groups)} 组")
    for paper_id, ids in sorted(dup_groups.items()):
        print(f"  {paper_id} <- db_ids {ids}:")
        for i in ids:
            print(f"      {i}: {title_by_id[i][:70]}")
    return mapping


if __name__ == "__main__":
    func()
