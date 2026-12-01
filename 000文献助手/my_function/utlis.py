"""
主函数辅助文件
"""

import urllib.request
import feedparser
import os
import re
import sqlite3

# =========================
# 创建数据库
# =========================

def init_database(db_name):

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()


    cursor.execute("""
    CREATE TABLE IF NOT EXISTS papers
    (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        arxiv_id TEXT UNIQUE,

        title TEXT,

        authors TEXT,

        published TEXT,

        updated TEXT,

        abstract TEXT,

        arxiv_url TEXT,

        pdf_url TEXT,

        keyword TEXT,

        status TEXT,

        created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    # 兼容旧数据库：如果 status 列不存在则添加
    try:
        cursor.execute("ALTER TABLE papers ADD COLUMN status TEXT")
    except sqlite3.OperationalError:
        pass

    # 兼容旧数据库：如果 keyword 列不存在则添加
    try:
        cursor.execute("ALTER TABLE papers ADD COLUMN keyword TEXT")
    except sqlite3.OperationalError:
        pass

    # 兼容旧数据库：如果 created_time 列不存在则添加
    try:
        cursor.execute("ALTER TABLE papers ADD COLUMN created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    except sqlite3.OperationalError:
        pass

    # 兼容旧数据库：如果 updated 列不存在则添加
    try:
        cursor.execute("ALTER TABLE papers ADD COLUMN updated TEXT")
    except sqlite3.OperationalError:
        pass


    conn.commit()

    conn.close()

# =========================
# 判断论文是否存在
# =========================

def paper_exists(arxiv_id, db_name):

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()


    cursor.execute(
        """
        SELECT id
        FROM papers
        WHERE arxiv_id=?
        """,
        (arxiv_id,)
    )


    result = cursor.fetchone()


    conn.close()


    return result is not None

# =========================
# 保存论文信息
# =========================

def save_to_database(
        paper,
        arxiv_id,
        pdf_url,
        db_name,
        keyword="",
        updated="",
        status="active"
):

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()


    authors = ",".join(
        [
            author.name
            for author in paper.authors
        ]
    )


    cursor.execute(
    """
    INSERT OR REPLACE INTO papers
    (
        arxiv_id,
        title,
        authors,
        published,
        updated,
        abstract,
        arxiv_url,
        pdf_url,
        keyword,
        status
    )

    VALUES
    (?,?,?,?,?,?,?,?,?,?)

    """,

    (

        arxiv_id,

        paper.title.strip(),

        authors,

        str(paper.published),

        updated,

        paper.summary.strip(),

        paper.link,

        pdf_url,

        keyword,

        status

    )

    )


    conn.commit()

    conn.close()


# =========================
# 查询论文的 updated 时间
# =========================

def get_paper_updated(arxiv_id, db_name):
    """查询论文的最近更新时间。

    返回：
        None —— 数据库中没有该论文（等价于 paper_exists 为 False）
        str  —— 数据库记录的 updated 时间
                （旧库补列前的数据可能为 None/空，此时视为无记录时间）
    """

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT updated
        FROM papers
        WHERE arxiv_id=?
        """,
        (arxiv_id,)
    )

    result = cursor.fetchone()

    conn.close()

    if result is None:
        return None

    return result[0]

# =========================
# 更新已存在论文的信息
# =========================

def update_paper(
        paper,
        arxiv_id,
        pdf_url,
        db_name,
        keyword="",
        updated=""
):
    """更新已存在论文的信息（用于 arXiv 侧有新版时同步）。

    与 save_to_database 的 INSERT OR REPLACE 不同：
    这里用 UPDATE 原地更新，保持 id 不变，
    避免替换行导致 id 变化影响其他依赖 id 的记录。
    """

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()

    authors = ",".join(
        [
            author.name
            for author in paper.authors
        ]
    )

    cursor.execute(
    """
    UPDATE papers
    SET title=?,
        authors=?,
        published=?,
        updated=?,
        abstract=?,
        arxiv_url=?,
        pdf_url=?,
        keyword=?
    WHERE arxiv_id=?

    """,

    (

        paper.title.strip(),

        authors,

        str(paper.published),

        updated,

        paper.summary.strip(),

        paper.link,

        pdf_url,

        keyword,

        arxiv_id

    )

    )

    conn.commit()

    conn.close()


# =========================
# 获取所有论文
# =========================

def get_all_papers(db_name):

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()

    cursor.execute("SELECT id, title, keyword FROM papers")

    papers = cursor.fetchall()

    conn.close()

    return papers


# =========================
# 删除论文记录
# =========================

def delete_paper(paper_id, db_name):

    conn = sqlite3.connect(db_name)

    cursor = conn.cursor()

    cursor.execute("DELETE FROM papers WHERE id=?", (paper_id,))

    conn.commit()

    conn.close()
