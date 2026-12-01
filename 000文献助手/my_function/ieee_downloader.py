# -*- coding: utf-8 -*-
"""
IEEE Xplore 论文下载器（REST API 模式）

功能:
- 从 search_data.py 的 SEARCH_GROUPS 读取关键词分组
- 按研究方向分组搜索（可控制年份区间 / 每条查询篇数）
- 下载 PDF（需要校园网 IP 认证或 my_function/ieee_cookies.txt 登录态）
- 元数据入库 db/ieee_papers.db，PDF/信息存 paper/<研究组>/<标题>/

安全保护（防封号）:
- 页间 / 篇间 / 查询间 / 分组间 全部随机延时
- 每条查询结果数上限 + 每次运行总量上限
- 遇到 429/403 自动指数退避，连续失败自动熔断
- 已入库论文自动跳过（幂等，可安全重复运行）
"""
import os
import re
import time
import random
import sqlite3
import argparse
import math
import requests
from datetime import date

try:
    from my_function import ieee_auth
    from my_function.search_data import SEARCH_GROUPS
except ImportError:  # 直接以脚本方式运行本文件时
    import ieee_auth
    from search_data import SEARCH_GROUPS

# =========================
# 安全配置（防封号，按需调整）
# =========================
MAX_RESULTS_PER_QUERY = 10      # 每条查询候选篇数上限（兼容旧参数，实际按每组目标自动分配）
MAX_PAPERS_PER_RUN = 800        # 每次运行累计入库上限（超过自动停止）
DEFAULT_YEAR_TO = date.today().year          # 默认结束年份（当前年）
DEFAULT_YEAR_FROM = DEFAULT_YEAR_TO - 2      # 默认起始年份（最近三年）

# ---- 每组抓取目标 ----
RECENT_PAPERS_PER_GROUP = 30   # 每组: 最近三年（按发表时间倒序）
CITED_PAPERS_PER_GROUP = 30    # 每组: 历史高被引（按引用数倒序）
CANDIDATES_PER_MODE = 45       # 每种排序模式每组收集的候选篇数（含去重/下载失败冗余）

SLEEP_PAGE = (2.0, 5.0)         # 搜索翻页间隔（秒，随机区间）
SLEEP_PAPER = (4.0, 9.0)        # 逐篇下载间隔
SLEEP_QUERY = (15.0, 30.0)      # 查询之间间隔
SLEEP_GROUP = (30.0, 60.0)      # 研究组之间间隔
BACKOFF_429 = (60.0, 120.0)     # 触发限流后的退避时长
MAX_CONSECUTIVE_FAILS = 3       # 连续失败查询数熔断阈值


def _sleep(interval):
    """在随机区间内延时，返回实际等待秒数."""
    t = random.uniform(*interval)
    time.sleep(t)
    return t


# =========================
# 数据库操作
# =========================

def _get_db(db_name="db/ieee_papers.db"):
    os.makedirs(os.path.dirname(db_name) or ".", exist_ok=True)
    conn = sqlite3.connect(db_name)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db(db_name="db/ieee_papers.db"):
    conn = _get_db(db_name)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS papers
    (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ieee_id TEXT UNIQUE,
        title TEXT,
        authors TEXT,
        published TEXT,
        abstract TEXT,
        ieee_url TEXT,
        pdf_url TEXT,
        keyword TEXT,
        status TEXT,
        created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    for col in ["ieee_id", "ieee_url", "pdf_url", "keyword", "status", "created_time", "citation_count", "mode"]:
        try:
            cursor.execute(f"ALTER TABLE papers ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass
    conn.commit()
    conn.close()


def _paper_exists(ieee_id, db_name="db/ieee_papers.db"):
    conn = _get_db(db_name)
    row = conn.execute("SELECT id FROM papers WHERE ieee_id=?", (ieee_id,)).fetchone()
    conn.close()
    return row is not None


def _save_paper(paper, db_name="db/ieee_papers.db"):
    conn = _get_db(db_name)
    conn.execute("""
    INSERT OR REPLACE INTO papers
    (ieee_id, title, authors, published, abstract, ieee_url, pdf_url, keyword, status,
     citation_count, mode)
    VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, (
        paper["ieee_id"], paper["title"], paper["authors"],
        paper["published"], paper["abstract"], paper["ieee_url"],
        paper["pdf_url"], paper["keyword"], paper.get("status", "active"),
        paper.get("citation_count", 0), paper.get("mode", "")
    ))
    conn.commit()
    conn.close()


# =========================
# 文件名处理
# =========================

def _safe_filename(title):
    return re.sub(r'[\\/:*?"<>|]', "", title)[:200]


# =========================
# REST API 搜索（带年份过滤 + 限流保护）
# =========================

def search_ieee(keyword, max_results=MAX_RESULTS_PER_QUERY,
                year_from=None, year_to=None, oa_only=False,
                sort_type="newest"):
    """通过 IEEE rest/search 搜索论文，返回论文信息列表.

    year_from / year_to: 过滤发表年份区间（None 表示不过滤）
    oa_only: 仅保留开放获取论文（校外无机构 IP 时使用）
    sort_type: 排序类型（IEEE 前端 sortType 字段），
               "newest"=按发表时间倒序，"paper-citations"=按引用数降序
    """
    max_results = min(max_results, 50)  # 单查询硬上限，防误配
    session = requests.Session()
    ieee_auth.load_ieee_cookies(session)
    session.headers.update({
        "User-Agent": ieee_auth.UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Content-Type": "application/json",
        "Origin": "https://ieeexplore.ieee.org",
        "Referer": "https://ieeexplore.ieee.org/",
    })

    payload = {
        "queryText": keyword,
        "pageNumber": "1",
        "returnFacets": ["ALL"],
        "returnType": "SEARCH",
        "rowsPerPage": "25",
        "sortType": sort_type,
    }
    if year_from and year_to:
        # IEEE 搜索页的年份区间 facet 格式: "2024_2026_Year"
        payload["ranges"] = [f"{year_from}_{year_to}_Year"]

    papers = []
    seen_ids = set()
    page = 1
    empty_streak = 0

    while len(papers) < max_results:
        payload["pageNumber"] = str(page)
        try:
            resp = session.post(
                "https://ieeexplore.ieee.org/rest/search",
                json=payload, timeout=30,
            )
        except Exception as e:
            print(f"    !! 搜索请求异常: {e}")
            break

        # ---- 限流 / 封禁保护 ----
        if resp.status_code == 429:
            wait = _sleep(BACKOFF_429)
            print(f"    !! 触发限流 429，退避 {wait:.0f}s 后重试...")
            continue  # 同一页重试
        if resp.status_code == 403:
            print("    !! 403 被拒绝（可能登录态失效或被风控），终止本次查询")
            break
        if resp.status_code != 200:
            print(f"    !! 搜索请求失败: HTTP {resp.status_code}")
            break

        try:
            data = resp.json()
        except Exception:
            print("    !! 返回非 JSON（可能被风控页拦截），终止本次查询")
            break

        records = data.get("records") or []
        if not records:
            empty_streak += 1
            if empty_streak >= 2:
                break
            break

        for item in records:
            if len(papers) >= max_results:
                break

            ieee_id = str(item.get("articleNumber", "")).strip()
            if not ieee_id or ieee_id in seen_ids:
                continue

            # 客户端年份二次校验（服务端过滤失灵时兜底）
            pub_year = item.get("publicationYear", "")
            if year_from and year_to:
                try:
                    y = int(str(pub_year)[:4])
                    if y < year_from or y > year_to:
                        continue
                except (ValueError, TypeError):
                    pass

            title = item.get("articleTitle", "").strip()
            if not title:
                continue

            # OA 过滤: 校外网络只抓开放获取
            if oa_only:
                at = (item.get("accessType") or {}).get("type", "")
                if at != "open-access":
                    continue

            seen_ids.add(ieee_id)
            authors_list = [a.get("name", "") for a in item.get("authors", []) if a.get("name")]
            papers.append({
                "ieee_id": ieee_id,
                "title": title,
                "authors": "; ".join(authors_list) if authors_list else "",
                "published": pub_year,
                "abstract": item.get("abstract", "") or "",
                "ieee_url": f"https://ieeexplore.ieee.org/document/{ieee_id}",
                "pdf_url": f"https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber={ieee_id}&ref=",
                "keyword": keyword,
                "citation_count": item.get("citationCount") or 0,
                "status": "active",
            })

        total_pages = int(data.get("totalPages", 1) or 1)
        if page >= total_pages:
            break
        page += 1
        _sleep(SLEEP_PAGE)

    print(f"    共找到 {len(papers)} 篇论文 (years={year_from}-{year_to}, sort={sort_type})")
    return papers


# =========================
# PDF 下载（委托 ieee_auth，含重试与限速）
# =========================

def _download_pdf(paper, save_path, max_retries=3):
    """下载单篇 PDF（需要校园网 IP 认证或 ieee_cookies.txt 登录态）."""
    return ieee_auth.download_pdf(paper, save_path, max_retries)


# =========================
# 单条查询处理（目录结构参照 main.py get_papers）
# =========================
_RUN_DOWNLOADED = set()  # 本进程内已处理的 ieee_id（跨查询去重）


def _process_papers(group_name, papers, budget=None,
                    db_name="db/ieee_papers.db", oa_only=False):
    """将已搜索到的论文逐篇下载并入库（供单查询/分组流程共用）.

    budget: 本次调用最多新下载篇数（None 不限制）
    返回: 新入库篇数
    """
    group_dir = group_name.replace(" ", "_")
    base_dir = os.path.join("paper", group_dir)
    os.makedirs(base_dir, exist_ok=True)

    newly = 0
    for i, paper in enumerate(papers):
        if budget is not None and newly >= budget:
            print(f"    -- 达到本次运行总量上限，停止本查询")
            break

        ieee_id = paper["ieee_id"]
        if ieee_id in _RUN_DOWNLOADED or _paper_exists(ieee_id, db_name):
            _RUN_DOWNLOADED.add(ieee_id)
            print(f"    [{i + 1}/{len(papers)}] 已存在，跳过: {paper['title'][:60]}...")
            continue

        safe_title = _safe_filename(paper["title"])
        paper_dir = os.path.join(base_dir, safe_title)
        os.makedirs(paper_dir, exist_ok=True)

        # 下载 PDF（失败则不入库，保持数据完整性）
        pdf_path = os.path.join(paper_dir, "paper.pdf")
        if not os.path.exists(pdf_path):
            if not _download_pdf(paper, pdf_path):
                print(f"    !! PDF 下载失败，跳过入库: {paper['title'][:60]}")
                continue

        # db 的 keyword 存研究组显示名（与 main.py 的 db_keyword 一致）
        paper["keyword"] = group_name

        info_path = os.path.join(paper_dir, "info.md")
        if not os.path.exists(info_path):
            with open(info_path, "w", encoding="utf-8") as f:
                f.write(
                    f"# {paper['title']}\n\n"
                    f"**IEEE ID:** {paper['ieee_id']}\n\n"
                    f"**Authors:** {paper['authors']}\n\n"
                    f"**Published:** {paper['published']}\n\n"
                    f"**Citations:** {paper.get('citation_count', '')}\n\n"
                    f"**Mode:** {paper.get('mode', '')}\n\n"
                    f"**URL:** {paper['ieee_url']}\n\n"
                    f"**PDF:** {paper['pdf_url']}\n\n"
                    f"**Source:** IEEE Xplore\n\n"
                    f"**Keyword:** {group_name}\n\n"
                    f"## Abstract\n\n{paper['abstract']}\n"
                )

        _save_paper(paper, db_name)
        _RUN_DOWNLOADED.add(ieee_id)
        newly += 1
        print(f"    [{i + 1}/{len(papers)}] OK 入库: {paper['title'][:50]}...")

        # 逐篇限速
        if i < len(papers) - 1:
            _sleep(SLEEP_PAPER)

    return newly


def get_papers(query, group_name, folder_name=None,
               max_results=MAX_RESULTS_PER_QUERY,
               year_from=DEFAULT_YEAR_FROM, year_to=DEFAULT_YEAR_TO,
               budget=None, db_name="db/ieee_papers.db", oa_only=False):
    """搜索单条 query 并下载入库（兼容旧调用）.

    group_name: 研究组显示名（如 "LOW ALTITUDE"），论文存 paper/<组名>/<标题>/
    folder_name: 兼容 main.py 签名保留（当前不建二级子目录）
    budget: 本次调用最多新下载篇数（None 不限制）
    返回: (papers, newly_downloaded)
    """
    print(f"\n{'=' * 60}")
    print(f"IEEE 查询: [{group_name}] {query}")
    print(f"{'=' * 60}")

    papers = search_ieee(query, max_results=max_results,
                         year_from=year_from, year_to=year_to,
                         sort_type="newest", oa_only=oa_only)
    newly = _process_papers(group_name, papers, budget=budget,
                            db_name=db_name, oa_only=oa_only)
    return papers, newly


# =========================
# 批量遍历 SEARCH_GROUPS（安全熔断）
# =========================

def run_all(year_from=DEFAULT_YEAR_FROM, year_to=DEFAULT_YEAR_TO,
            max_results_per_query=MAX_RESULTS_PER_QUERY,
            max_papers_per_run=MAX_PAPERS_PER_RUN,
            only_group=None, db_name="db/ieee_papers.db", oa_only=False):
    """按研究组抓取: 每组近三年30篇（按时间倒序） + 高被引30篇（按引用数倒序）.

    每组流程:
    1. 用组内全部查询收集候选池（近三年按时间 / 全年份按引用，两种排序各收集一次）
    2. 近三年池按发表时间倒序取 30 篇
    3. 高被引池去掉与近三年重复后，按引用数倒序取 30 篇
    only_group: 只跑指定研究组（名称不区分大小写匹配）
    返回: 本次新入库总篇数
    """
    _RUN_DOWNLOADED.clear()
    _init_db(db_name)

    groups = list(SEARCH_GROUPS.items())
    if only_group:
        groups = [(k, v) for k, v in groups if k.upper() == only_group.upper()]
        if not groups:
            print(f"!! 未找到研究组: {only_group}")
            return 0

    total_new = 0
    consecutive_fails = 0

    print(f"\nIEEE 批量抓取: {len(groups)} 组 | "
          f"每组目标: 近三年 {RECENT_PAPERS_PER_GROUP} 篇(按时间) + "
          f"高被引 {CITED_PAPERS_PER_GROUP} 篇(按引用) | "
          f"年份 {year_from}-{year_to} | 单次运行上限 {max_papers_per_run}")

    for gi, (group_name, queries) in enumerate(groups):
        if total_new >= max_papers_per_run:
            print(f"\n== 达到本次运行总量上限 {max_papers_per_run}，提前结束 ==")
            break

        n_q = len(queries)
        # 每种排序模式在组内分摊候选数（含冗余），单查询硬上限 50
        per_query = min(50, max(1, math.ceil(CANDIDATES_PER_MODE / n_q)))

        print(f"\n\n########## [{gi + 1}/{len(groups)}] 研究组: {group_name} "
              f"({n_q} 条查询 x 2 种排序, 每查询候选 {per_query}) ##########")

        recent_pool = {}
        cited_pool = {}

        for qi, (query, _folder) in enumerate(queries):
            # ---- 近三年, 按发表时间倒序 ----
            try:
                papers = search_ieee(
                    query, max_results=per_query,
                    year_from=year_from, year_to=year_to,
                    sort_type="newest", oa_only=oa_only)
            except Exception as e:
                print(f"    !! 近三年查询异常: {e}")
                papers = []
            for p in papers:
                p["mode"] = "recent"
                recent_pool.setdefault(p["ieee_id"], p)

            # ---- 全部年份, 按引用数倒序 ----
            _sleep(SLEEP_QUERY)
            try:
                papers = search_ieee(
                    query, max_results=per_query,
                    sort_type="paper-citations", oa_only=oa_only)
            except Exception as e:
                print(f"    !! 高被引查询异常: {e}")
                papers = []
            for p in papers:
                p["mode"] = "cited"
                cited_pool.setdefault(p["ieee_id"], p)

            if recent_pool or cited_pool:
                consecutive_fails = 0
            else:
                consecutive_fails += 1

            # 连续失败熔断（避免无效请求刷接口）
            if consecutive_fails >= MAX_CONSECUTIVE_FAILS:
                print(f"\n== 连续 {consecutive_fails} 条查询无结果/失败，熔断停止 ==")
                return total_new

            if qi < n_q - 1:
                t = _sleep(SLEEP_QUERY)
                print(f"    -- 查询间隔 {t:.0f}s")

        # ---- 组内筛选 ----
        def _year(p):
            try:
                return int(str(p.get("published", ""))[:4])
            except (ValueError, TypeError):
                return 0

        def _cites(p):
            try:
                return int(p.get("citation_count") or 0)
            except (ValueError, TypeError):
                return 0

        recent_sorted = sorted(
            recent_pool.values(),
            key=lambda p: (-_year(p), -_cites(p)),
        )[:RECENT_PAPERS_PER_GROUP]

        selected_ids = {p["ieee_id"] for p in recent_sorted}
        cited_sorted = sorted(
            (p for p in cited_pool.values() if p["ieee_id"] not in selected_ids),
            key=lambda p: (-_cites(p), -_year(p)),
        )[:CITED_PAPERS_PER_GROUP]

        final_papers = recent_sorted + cited_sorted
        for p in cited_sorted:
            p["mode"] = "cited"

        print(f"\n== [{group_name}] 筛选结果: 近三年 {len(recent_sorted)} 篇 + "
              f"高被引 {len(cited_sorted)} 篇, 共 {len(final_papers)} 篇待下载 ==")

        remaining = max_papers_per_run - total_new
        if remaining <= 0:
            break
        newly = _process_papers(group_name, final_papers, budget=remaining,
                                db_name=db_name, oa_only=oa_only)
        total_new += newly

        if gi < len(groups) - 1 and total_new < max_papers_per_run:
            t = _sleep(SLEEP_GROUP)
            print(f"\n-- 分组间隔 {t:.0f}s")

    print(f"\n{'=' * 60}")
    print(f"全部完成！本次新入库 {total_new} 篇")
    print(f"{'=' * 60}")
    return total_new


# =========================
# CLI 入口
# =========================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="IEEE Xplore 批量抓取（安全限速版）")
    parser.add_argument("--year-from", type=int, default=DEFAULT_YEAR_FROM,
                        help="起始年份（默认 %(default)s）")
    parser.add_argument("--year-to", type=int, default=DEFAULT_YEAR_TO,
                        help="结束年份（默认 %(default)s）")
    parser.add_argument("--max-results", type=int, default=MAX_RESULTS_PER_QUERY,
                        help="每条查询候选篇数上限（实际按每组目标自动分配，默认 %(default)s）")
    parser.add_argument("--max-papers", type=int, default=MAX_PAPERS_PER_RUN,
                        help="本次运行最多入库篇数（默认 %(default)s）")
    parser.add_argument("--group", type=str, default=None,
                        help="只跑指定研究组（如 'LOW ALTITUDE'）")
    parser.add_argument("--db", type=str, default="db/ieee_papers.db")
    parser.add_argument("--oa-only", action="store_true",
                        help="仅抓取开放获取论文（校外无机构 IP 时使用）")
    args = parser.parse_args()

    run_all(
        year_from=args.year_from,
        year_to=args.year_to,
        max_results_per_query=args.max_results,
        max_papers_per_run=args.max_papers,
        only_group=args.group,
        db_name=args.db,
        oa_only=args.oa_only,
    )
