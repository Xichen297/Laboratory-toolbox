"""
一次性回填脚本：从 arXiv API 获取每篇论文的更新时间（updated），写入 papers 表。

背景：
    RSS 订阅改为按"论文在 arXiv 上的更新时间"筛选（今天 update 的论文才推送）。
    但当前数据库没有 updated 列、本地数据也没有该字段，
    因此需要从 arXiv API 批量拉取每篇论文的 updated 日期回填。

用法：
    python backfill_paper_updated.py

说明：
    - 自动给 papers 表补 updated TEXT 列（不存在时）
    - 按 arXiv API 返回的 <updated> 写入；updated 为空或与 published 相同时用 published
    - 存储格式统一为 YYYY-MM-DD（与 published 一致，方便筛选与显示）
    - 分批请求（每批 100 篇，间隔 3 秒），遵守 arXiv API 限流要求
"""

import re
import sqlite3
import time
import urllib.request
import xml.etree.ElementTree as ET

# 项目根目录数据库（与 Back-end.py 保持一致）
DB_PATH = "db/papers.db"

# arXiv API 批量查询接口（id_list 逗号分隔，一次最多 2000 个）
ARXIV_API = "http://export.arxiv.org/api/query?id_list={ids}&max_results=2000"

# Atom 命名空间
NS = {"a": "http://www.w3.org/2005/Atom"}

# 每批请求的论文数（响应体积控制，避免单次响应过大超时）
BATCH_SIZE = 100

# 批次间间隔（秒），arXiv 限流要求 3 秒/请求
SLEEP_SECONDS = 3


def ensure_updated_column(conn):
    """给 papers 表补 updated 列（不存在时），与 my_function/utlis.py 的兼容逻辑一致。"""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(papers)")}
    if "updated" not in cols:
        conn.execute("ALTER TABLE papers ADD COLUMN updated TEXT")
        conn.commit()
        print("[表结构] papers 表已新增 updated 列")
    else:
        print("[表结构] papers 表已有 updated 列")


def extract_arxiv_id(entry_id):
    """从 arXiv API 的 entry id（http://arxiv.org/abs/XXXX.XXXXXvN）提取不带版本号的 arxiv_id。"""
    m = re.search(r"arxiv\.org/abs/([^/]+)$", entry_id)
    if not m:
        return None
    return re.sub(r"v\d+$", "", m.group(1).strip())


def fetch_batch(arxiv_ids):
    """请求 arXiv API 获取一批论文的 updated 时间。

    返回：
        {arxiv_id: {"updated": "YYYY-MM-DD", "published": "YYYY-MM-DD"}}
    """
    url = ARXIV_API.format(ids=",".join(arxiv_ids))
    req = urllib.request.Request(url, headers={"User-Agent": "paper-sync/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read().decode("utf-8")

    root = ET.fromstring(data)
    result = {}
    for entry in root.findall("a:entry", NS):
        aid = extract_arxiv_id(entry.findtext("a:id", "", NS))
        if not aid:
            continue
        published = (entry.findtext("a:published", "", NS) or "")[:10]
        updated = (entry.findtext("a:updated", "", NS) or "")[:10]
        result[aid] = {"published": published, "updated": updated}
    return result


def main():
    conn = sqlite3.connect(DB_PATH)
    ensure_updated_column(conn)

    # 读取所有论文 arxiv_id（跳过回填过的）
    rows = conn.execute(
        "SELECT arxiv_id FROM papers WHERE arxiv_id IS NOT NULL AND arxiv_id != ''"
    ).fetchall()
    all_ids = [r[0] for r in rows]
    print(f"[论文] 共 {len(all_ids)} 篇需要查询")

    filled = 0
    today = time.strftime("%Y-%m-%d")
    today_updated = 0

    for i in range(0, len(all_ids), BATCH_SIZE):
        batch = all_ids[i : i + BATCH_SIZE]
        info = fetch_batch(batch)
        print(f"[批次] {i + 1}-{i + len(batch)} 篇，API 返回 {len(info)} 篇")

        for aid in batch:
            data = info.get(aid)
            if not data:
                print(f"  [跳过] arXiv 查无此论文: {aid}")
                continue
            # 与 main.py 语义一致：updated 缺失或等于 published 时退回 published
            updated = data["updated"] or data["published"]
            if not updated:
                updated = data["published"]
            if updated == data["published"] and data["published"]:
                updated = data["published"]

            conn.execute("UPDATE papers SET updated = ? WHERE arxiv_id = ?", (updated, aid))
            filled += 1
            if updated == today:
                today_updated += 1

        conn.commit()
        if i + BATCH_SIZE < len(all_ids):
            time.sleep(SLEEP_SECONDS)

    conn.commit()
    conn.close()
    print(f"\n[完成] 回填 {filled} 篇，其中 updated 为今天（{today}）的 {today_updated} 篇")


if __name__ == "__main__":
    main()
