# =========================
# 数据持久层（SQLite）
# =========================
# 三张核心表 + merge_history + seq 序列表:
#   papers            论文逻辑实体（canonical 元数据）
#   paper_records     来源记录（每条 record 属于一个 paper_id）
#   paper_identifiers 标识符表（(type, identifier) 唯一约束，防并发重复建实体）
#   merge_history     合并历史（支持 split 撤销）
#   seq               PAPER-xxxxxx 序列生成
#
# 并发安全:
#   WAL + busy_timeout + threading 锁；
#   identifier 撞唯一约束 -> 捕获 IntegrityError -> 回查胜出 paper_id。
# =========================

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from .normalizer import normalize_title

logger = logging.getLogger("paper_dedup.repository")

_DDL = """
CREATE TABLE IF NOT EXISTS papers (
    paper_id          TEXT PRIMARY KEY,
    canonical_title   TEXT NOT NULL DEFAULT '',
    canonical_authors TEXT NOT NULL DEFAULT '',
    canonical_abstract TEXT NOT NULL DEFAULT '',
    canonical_venue   TEXT NOT NULL DEFAULT '',
    canonical_doi     TEXT NOT NULL DEFAULT '',
    first_seen_at     TEXT NOT NULL,
    last_updated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paper_records (
    record_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id     TEXT NOT NULL REFERENCES papers(paper_id),
    source       TEXT NOT NULL,
    source_id    TEXT NOT NULL DEFAULT '',
    url          TEXT NOT NULL DEFAULT '',
    title        TEXT NOT NULL DEFAULT '',
    authors      TEXT NOT NULL DEFAULT '',
    abstract     TEXT NOT NULL DEFAULT '',
    published_at TEXT NOT NULL DEFAULT '',
    updated_at   TEXT NOT NULL DEFAULT '',
    venue        TEXT NOT NULL DEFAULT '',
    doi          TEXT NOT NULL DEFAULT '',
    arxiv_id     TEXT NOT NULL DEFAULT '',
    version      TEXT NOT NULL DEFAULT '',
    raw_metadata TEXT NOT NULL DEFAULT '{}',
    title_norm   TEXT NOT NULL DEFAULT '',
    UNIQUE(source, source_id)
);
CREATE INDEX IF NOT EXISTS idx_records_paper ON paper_records(paper_id);
CREATE INDEX IF NOT EXISTS idx_records_title_norm ON paper_records(title_norm);

CREATE TABLE IF NOT EXISTS paper_identifiers (
    identifier_type TEXT NOT NULL,
    identifier      TEXT NOT NULL,
    paper_id        TEXT NOT NULL REFERENCES papers(paper_id),
    PRIMARY KEY (identifier_type, identifier)
);
CREATE INDEX IF NOT EXISTS idx_identifiers_paper ON paper_identifiers(paper_id);

CREATE TABLE IF NOT EXISTS merge_history (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    source_paper_id  TEXT NOT NULL,
    target_paper_id  TEXT NOT NULL,
    reason           TEXT NOT NULL DEFAULT '',
    confidence       REAL NOT NULL DEFAULT 0.0,
    timestamp        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seq (
    name  TEXT PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);
"""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Repository:
    """SQLite 持久层"""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._init_db()

    # ---------- 连接 ----------

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def _conn(self):
        """
        连接上下文：持锁 + 提交/回滚 + 用完关闭。
        必须显式 close——Windows 上不关闭会一直占住 db 文件句柄，
        临时测试库将无法删除，且连接越积越多。
        """
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript(_DDL)

    # ---------- 序列 ----------

    def next_paper_id(self):
        """
        生成下一个 PAPER-000001 序列号。
        事务内 UPDATE seq SET value=value+1（行级写锁串行化，天然并发安全）。
        """
        with self._conn() as conn:
            now = now_iso()
            cur = conn.execute(
                "INSERT INTO seq(name, value) VALUES('paper', 0) "
                "ON CONFLICT(name) DO NOTHING"
            )
            cur = conn.execute(
                "UPDATE seq SET value = value + 1 WHERE name = 'paper' RETURNING value"
            )
            value = cur.fetchone()["value"]
            conn.commit()
            return f"PAPER-{value:06d}"

    # ---------- 写入 ----------

    def create_paper(self, paper_id, title="", authors="", abstract="", venue="", doi=""):
        """新建实体（供 resolver 新建路径调用）"""
        now = now_iso()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO papers(paper_id, canonical_title, canonical_authors, "
                "canonical_abstract, canonical_venue, canonical_doi, "
                "first_seen_at, last_updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (paper_id, title or "", authors or "", abstract or "",
                 venue or "", doi or "", now, now),
            )
            conn.commit()

    def insert_record(self, record, paper_id):
        """
        插入一条来源记录并返回 record_id。
        撞 (source, source_id) 唯一约束时（重复抓取同一记录）返回已有 record_id。
        """
        record_data = {
            "paper_id": paper_id,
            "source": record.source,
            "source_id": record.source_id,
            "url": record.url or "",
            "title": record.title or "",
            "authors": json.dumps(record.authors, ensure_ascii=False) if record.authors else "",
            "abstract": record.abstract or "",
            "published_at": record.published_at or "",
            "updated_at": record.updated_at or "",
            "venue": record.venue or "",
            "doi": record.doi or "",
            "arxiv_id": record.arxiv_id or "",
            "version": record.version or "",
            "raw_metadata": json.dumps(record.raw_metadata or {}, ensure_ascii=False),
            "title_norm": normalize_title(record.title),
        }
        with self._conn() as conn:
            try:
                cur = conn.execute(
                    "INSERT INTO paper_records(paper_id, source, source_id, url, title, "
                    "authors, abstract, published_at, updated_at, venue, doi, arxiv_id, "
                    "version, raw_metadata, title_norm) "
                    "VALUES(:paper_id, :source, :source_id, :url, :title, :authors, "
                    ":abstract, :published_at, :updated_at, :venue, :doi, :arxiv_id, "
                    ":version, :raw_metadata, :title_norm)",
                    record_data,
                )
                conn.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                # 同 (source, source_id) 已存在：改挂到目标实体并复用 record_id。
                # 必须在同一连接内完成（外层已持 self._lock，再调 move_record
                # 会因 Lock 不可重入而自锁死）
                conn.rollback()
                row = conn.execute(
                    "SELECT record_id FROM paper_records WHERE source=? AND source_id=?",
                    (record.source, record.source_id),
                ).fetchone()
                if row:
                    conn.execute(
                        "UPDATE paper_records SET paper_id=? WHERE record_id=?",
                        (paper_id, row["record_id"]),
                    )
                    conn.commit()
                    return row["record_id"]
                raise

    def add_identifiers(self, paper_id, identifiers):
        """
        绑定标识符到实体。撞唯一约束的标识符跳过（已归属其他实体时不覆盖）。
        返回实际新增数。
        """
        added = 0
        with self._conn() as conn:
            for ident in identifiers:
                if not ident.identifier_type or not ident.identifier:
                    continue
                try:
                    conn.execute(
                        "INSERT INTO paper_identifiers(identifier_type, identifier, paper_id) "
                        "VALUES(?,?,?)",
                        (ident.identifier_type, ident.identifier, paper_id),
                    )
                    added += 1
                except sqlite3.IntegrityError:
                    pass  # 已存在：并发/重复，跳过
            conn.commit()
        return added

    # ---------- 查询 ----------

    def find_by_identifier(self, identifier_type, identifier):
        """按规范化标识符精确查实体，未命中返回 None"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT paper_id FROM paper_identifiers WHERE identifier_type=? AND identifier=?",
                (identifier_type, identifier),
            ).fetchone()
            return row["paper_id"] if row else None

    def find_by_title_norm(self, title_norm):
        """按归一化标题精确查实体（可能多个），返回 paper_id 列表"""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT paper_id FROM paper_records WHERE title_norm=?",
                (title_norm,),
            ).fetchall()
            return [r["paper_id"] for r in rows]

    def get_all_latest_records(self):
        """全库每个实体的最新来源记录（完整字段），用于候选粗筛与比较"""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT r.* "
                "FROM paper_records r "
                "JOIN (SELECT paper_id, MAX(record_id) AS max_id "
                "      FROM paper_records GROUP BY paper_id) latest "
                "ON r.record_id = latest.max_id"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_paper_records(self, paper_id):
        """实体的全部来源记录（按记录 ID 升序）"""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM paper_records WHERE paper_id=? ORDER BY record_id",
                (paper_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_record(self, record_id):
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM paper_records WHERE record_id=?", (record_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_identifiers(self, paper_id):
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT identifier_type, identifier FROM paper_identifiers WHERE paper_id=?",
                (paper_id,),
            ).fetchall()
            return [(r["identifier_type"], r["identifier"]) for r in rows]

    def get_paper(self, paper_id):
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM papers WHERE paper_id=?", (paper_id,)
            ).fetchone()
            return dict(row) if row else None

    # ---------- 迁移 / 更新 ----------

    def move_record(self, record_id, target_paper_id):
        """把一条记录改挂到目标实体"""
        with self._conn() as conn:
            conn.execute(
                "UPDATE paper_records SET paper_id=? WHERE record_id=?",
                (target_paper_id, record_id),
            )
            conn.commit()

    def move_records(self, source_paper_id, target_paper_id):
        """把某实体下全部记录迁移到目标实体，返回迁移数"""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE paper_records SET paper_id=? WHERE paper_id=?",
                (target_paper_id, source_paper_id),
            )
            conn.commit()
            return cur.rowcount

    def move_identifiers(self, source_paper_id, target_paper_id):
        """迁移标识符（冲突跳过），返回迁移数"""
        moved = 0
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT identifier_type, identifier FROM paper_identifiers WHERE paper_id=?",
                (source_paper_id,),
            ).fetchall()
            for typ, ident in rows:
                try:
                    conn.execute(
                        "UPDATE paper_identifiers SET paper_id=? "
                        "WHERE identifier_type=? AND identifier=?",
                        (target_paper_id, typ, ident),
                    )
                    moved += 1
                except sqlite3.IntegrityError:
                    pass  # 目标已有同标识符，跳过
            conn.commit()
        return moved

    def update_canonical(self, paper_id, title, authors, abstract, venue="", doi=""):
        with self._conn() as conn:
            conn.execute(
                "UPDATE papers SET canonical_title=?, canonical_authors=?, "
                "canonical_abstract=?, canonical_venue=?, canonical_doi=?, "
                "last_updated_at=? WHERE paper_id=?",
                (title, authors, abstract, venue, doi, now_iso(), paper_id),
            )
            conn.commit()

    def touch_paper(self, paper_id):
        with self._conn() as conn:
            conn.execute(
                "UPDATE papers SET last_updated_at=? WHERE paper_id=?",
                (now_iso(), paper_id),
            )
            conn.commit()

    def delete_paper_if_empty(self, paper_id):
        """实体下无记录时删除实体（split 撤销用），返回是否删除"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM paper_records WHERE paper_id=?",
                (paper_id,),
            ).fetchone()
            if row["c"] == 0:
                conn.execute("DELETE FROM papers WHERE paper_id=?", (paper_id,))
                conn.execute(
                    "DELETE FROM paper_identifiers WHERE paper_id=?", (paper_id,)
                )
                conn.commit()
                return True
            return False

    # ---------- 合并历史 ----------

    def log_merge(self, source_paper_id, target_paper_id, reason, confidence):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO merge_history(source_paper_id, target_paper_id, reason, "
                "confidence, timestamp) VALUES(?,?,?,?,?)",
                (source_paper_id, target_paper_id, reason, confidence, now_iso()),
            )
            conn.commit()

    def get_merge_history(self, record_id=None, paper_id=None):
        """查询合并历史（split 撤销时定位源实体用）"""
        with self._conn() as conn:
            if paper_id:
                rows = conn.execute(
                    "SELECT * FROM merge_history WHERE source_paper_id=? OR target_paper_id=?",
                    (paper_id, paper_id),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM merge_history").fetchall()
            return [dict(r) for r in rows]
