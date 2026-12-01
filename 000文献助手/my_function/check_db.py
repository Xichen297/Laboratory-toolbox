"""
对照 papers.db 与 paper/ 文件夹，以统一论文 ID 为匹配键执行双向同步：
- arXiv 论文：arxiv_id（如 2107.10707）
- IEEE 论文：ieee-<IEEE ID>（如 ieee-11075604）

1. paper/ 中有但 DB 中没有 → 从 info.md 解析元数据并插入 DB
2. DB 中有但 paper/ 中没有 → 删除 DB 记录
3. ID 匹配但 title/keyword/updated 不一致 → 更新 DB 以匹配本地

updated（arXiv 最近更新时间）同步规则：
- parse_info_md 解析 info.md 的 "**Updated:**" 字段
- 新增论文时把该字段写入 DB（IEEE 论文通常没有该字段，则为空）
- 仅当 info.md 中存在 Updated 字段时才会更新 DB 的 updated 列；
  info.md 没有该字段（旧数据）时保持 DB 原值，避免把已回填的时间清空

说明：IEEE 论文复用 DB 的 arxiv_id 列存放统一 ID（ieee- 前缀），避免改动表结构；
该列有 UNIQUE 约束，ieee- 前缀不会与 arXiv ID 冲突。
"""

import sqlite3
import re
import sys
from pathlib import Path

# 输出重定向（管道/IDE）时固定 UTF-8，避免中文乱码；终端交互时保持系统编码
if not sys.stdout.isatty():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PAPER_DIR = Path(r"D:\Desktop\实验室工具箱\000文献助手\paper")
DB_PATH = r"D:\Desktop\实验室工具箱\000文献助手\db\papers.db"


def strip_arxiv_version(aid: str) -> str:
    """去除 arxiv_id 的版本后缀 (v1, v2, ...)"""
    return re.sub(r"v\d+$", "", aid.strip())


def get_paper_id(info: dict) -> str:
    """统一论文 ID：arXiv 论文用 arxiv_id，IEEE 论文用 ieee- 前缀"""
    if info.get("arxiv_id"):
        return info["arxiv_id"]
    if info.get("ieee_id"):
        return f"ieee-{info['ieee_id']}"
    return ""


def parse_info_md(info_path: Path) -> dict:
    """从 info.md 中提取论文元数据"""
    if not info_path.exists():
        return {}

    text = info_path.read_text(encoding="utf-8")
    data = {}

    m = re.search(r"^# (.+)", text, re.MULTILINE)
    if m:
        data["title"] = m.group(1).strip()

    m = re.search(r"\*\*ArXiv ID:\*\*[ \t]*([\w./]+)", text)
    if m:
        data["arxiv_id"] = strip_arxiv_version(m.group(1))

    m = re.search(r"\*\*IEEE ID:\*\*[ \t]*(\d+)", text)
    if m:
        data["ieee_id"] = m.group(1)

    m = re.search(r"\*\*Authors:\*\*[ \t]*(.*)", text)
    if m:
        data["authors"] = m.group(1).strip()

    m = re.search(r"\*\*Published:\*\*[ \t]*(.+)", text)
    if m:
        data["published"] = m.group(1).strip()

    m = re.search(r"\*\*Updated:\*\*[ \t]*(.+)", text)
    if m:
        data["updated"] = m.group(1).strip()

    m = re.search(r"\*\*URL:\*\*[ \t]*(.+)", text)
    if m:
        data["arxiv_url"] = m.group(1).strip()

    m = re.search(r"\*\*PDF:\*\*[ \t]*(.+)", text)
    if m:
        data["pdf_url"] = m.group(1).strip()

    m = re.search(r"## Abstract\s*\n+(.+?)(?:\n*(?:---|\Z))", text, re.DOTALL)
    if m:
        data["abstract"] = m.group(1).strip()

    return data


def scan_folders() -> tuple:
    """扫描 paper/ 目录，以统一论文 ID 为键
    返回 (papers, no_info, unidentifiable)
    - papers: {paper_id: {...}}
    - no_info: 含 PDF 但无 info.md 的文件夹
    - unidentifiable: 有 info.md 但解析不出论文 ID 的文件夹
    """
    papers = {}
    no_info = []
    unidentifiable = []

    if not PAPER_DIR.exists():
        return papers, no_info, unidentifiable

    for info_path in PAPER_DIR.rglob("info.md"):
        paper_dir = info_path.parent
        info = parse_info_md(info_path)

        # keyword = paper/ 下论文目录的父级相对路径（如 "AI_DN"），
        # 下划线转回空格以匹配数据库显示名（"AI_DN" -> "AI DN"）
        keyword = paper_dir.relative_to(PAPER_DIR).parent.as_posix().replace("_", " ")

        paper_id = get_paper_id(info)
        if not paper_id:
            unidentifiable.append((keyword, paper_dir.name, paper_dir))
            continue

        papers[paper_id] = {
            "keyword": keyword,
            "title": info.get("title", paper_dir.name),
            "folder_path": paper_dir,
            "info": info,
        }

    # 含 PDF 但无 info.md 的文件夹视为不完整论文目录
    for d in PAPER_DIR.rglob("*"):
        if not d.is_dir():
            continue
        has_pdf = any(d.glob("*.pdf"))
        has_info = (d / "info.md").exists()
        if has_pdf and not has_info:
            keyword = d.relative_to(PAPER_DIR).parent.as_posix().replace("_", " ")
            no_info.append((keyword, d.name, d))

    return papers, no_info, unidentifiable


def get_db_papers(cursor) -> dict:
    """获取 DB 中所有论文，以统一 ID（arxiv_id 列）为键"""
    cursor.execute("SELECT id, arxiv_id, title, keyword, status, updated FROM papers")
    db = {}
    for row in cursor.fetchall():
        db[row[1]] = {
            "id": row[0],
            "title": row[2],
            "keyword": row[3],
            "status": row[4],
            "updated": row[5] or "",
        }
    return db


def func():
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # 1. 扫描本地文件夹
    folder_papers, no_info, unidentifiable = scan_folders()
    n_arxiv = sum(1 for v in folder_papers.values() if v["info"].get("arxiv_id"))
    n_ieee = len(folder_papers) - n_arxiv
    print(f"[扫描] paper/ 中共发现 {len(folder_papers)} 篇论文（arXiv {n_arxiv} + IEEE {n_ieee}）")
    if no_info:
        print(f"      其中 {len(no_info)} 篇无 info.md，跳过")
    if unidentifiable:
        print(f"      其中 {len(unidentifiable)} 篇 info.md 中无论文 ID，跳过")

    # 2. 获取 DB 记录
    db_papers = get_db_papers(cursor)
    print(f"[扫描] papers.db 中共有 {len(db_papers)} 条记录")

    folder_ids = set(folder_papers.keys())
    db_ids = set(db_papers.keys())

    # 3. folder 有但 DB 没有 → 插入
    to_insert = folder_ids - db_ids
    print(f"\n[补充] 本地有但 DB 没有: {len(to_insert)} 篇")

    for pid in sorted(to_insert):
        fp = folder_papers[pid]
        info = fp["info"]
        cursor.execute(
            """INSERT INTO papers
               (arxiv_id, title, authors, published, updated, abstract,
                arxiv_url, pdf_url, keyword, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')""",
            (
                pid,  # arXiv: 2107.10707；IEEE: ieee-11075604
                fp["title"],
                info.get("authors", ""),
                info.get("published", ""),
                info.get("updated", ""),
                info.get("abstract", ""),
                info.get("arxiv_url", ""),
                info.get("pdf_url", ""),
                fp["keyword"],
            ),
        )
        print(f"  + [{fp['keyword']}] {fp['title'][:60]}")

    # 4. DB 有但 folder 没有 → 删除
    to_delete = db_ids - folder_ids
    print(f"\n[清理] DB 有但本地没有: {len(to_delete)} 篇")

    for pid in sorted(to_delete):
        d = db_papers[pid]
        cursor.execute("DELETE FROM papers WHERE arxiv_id = ?", (pid,))
        print(f"  - [{d['keyword']}] {d['title'][:60]}")

    # 5. ID 匹配但 keyword/title/updated 不一致 → 更新 DB
    # updated 同步规则：仅当 info.md 存在 Updated 字段时才更新 DB 的 updated；
    # info.md 没有该字段（旧数据）时保持 DB 原值，避免清空已回填的更新时间
    common = folder_ids & db_ids
    to_update = []
    for pid in common:
        fp = folder_papers[pid]
        db = db_papers[pid]
        info_updated = fp["info"].get("updated")
        updated_diff = bool(info_updated) and info_updated != db["updated"]
        if (
            fp["keyword"] != db["keyword"]
            or fp["title"] != db["title"]
            or updated_diff
        ):
            to_update.append(pid)

    print(f"\n[更新] ID 匹配但需更新: {len(to_update)} 篇")

    for pid in sorted(to_update):
        fp = folder_papers[pid]
        db = db_papers[pid]
        cursor.execute(
            "UPDATE papers SET title = ?, keyword = ? WHERE arxiv_id = ?",
            (fp["title"], fp["keyword"], pid),
        )
        # info.md 有 Updated 字段且与 DB 不同 → 单独同步 updated
        info_updated = fp["info"].get("updated")
        if bool(info_updated) and info_updated != db["updated"]:
            cursor.execute(
                "UPDATE papers SET updated = ? WHERE arxiv_id = ?",
                (info_updated, pid),
            )
            print(
                f"  ~ updated: {db['updated'] or '（空）'} -> {info_updated}"
                f"  {fp['title'][:50]}"
            )
        else:
            print(f"  ~ [{db['keyword']}] -> [{fp['keyword']}] {fp['title'][:60]}")

    conn.commit()

    # 6. 重建外部内容 FTS 索引，保证新增/删除的论文可被全文检索
    cursor.execute("INSERT INTO papers_fts(papers_fts) VALUES('rebuild')")
    conn.commit()

    # 7. 汇总
    print(f"\n[完成] 新增 {len(to_insert)} | 删除 {len(to_delete)} | 更新 {len(to_update)}")

    # 8. 验证
    db_after = get_db_papers(cursor)
    folder_after, _, _ = scan_folders()

    db_set = set(db_after.keys())
    folder_set = set(folder_after.keys())

    if db_set == folder_set:
        mismatches = 0
        for pid in db_set:
            info_updated = folder_after[pid]["info"].get("updated")
            updated_ok = (
                not bool(info_updated)
                or info_updated == db_after[pid]["updated"]
            )
            if (
                db_after[pid]["keyword"] != folder_after[pid]["keyword"]
                or db_after[pid]["title"] != folder_after[pid]["title"]
                or not updated_ok
            ):
                mismatches += 1
        if mismatches == 0:
            print(f"[验证] paper/ 与 papers.db 完全一致（共 {len(folder_set)} 篇）")
        else:
            print(f"[验证] 仍有 {mismatches} 处 keyword/title/updated 不一致")
    else:
        extra_db = db_set - folder_set
        extra_folder = folder_set - db_set
        if extra_db:
            print(f"[警告] DB 多余: {len(extra_db)} 条")
        if extra_folder:
            print(f"[警告] 本地多余: {len(extra_folder)} 条")

    conn.close()


if __name__ == "__main__":
    func()