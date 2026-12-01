"""
RSS 服务层

职责：
- 获取当天日期
- 查询数据库，筛选当天在 arXiv 上更新过（updated 为今天）的论文
- 把数据库行转换为 RSS item 数据
- 组装 /api/rss/info 所需的元信息

筛选字段说明：
- updated 列记录论文在 arXiv 上的最后更新时间（YYYY-MM-DD），
  由爬虫 main.py / 回填脚本 backfill_paper_updated.py 维护。
  "当天论文" = substr(updated, 1, 10) 为当天日期的论文。
- 历史遗留数据若无 updated（NULL 或空串），退回 published（arXiv 发布时间），
  与 main.py 的语义一致（论文从未更新过时 updated 等于 published）。
- 不使用 created_time（本地入库时间），因为它会随本地重建/同步变化，
  不代表论文本身的更新时间。
"""

import os
import sqlite3
from datetime import date, datetime, timezone
from email.utils import format_datetime

# 项目根目录（backend/services/ 上溯三级：services -> backend -> 项目根）
BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# 论文数据库路径，与 Back-end.py 保持一致
DB_PATH = os.path.join(BASE_DIR, "db", "papers.db")

# RSS 频道标题 / 描述（与 /api/rss/info 返回一致）
RSS_TITLE = "Daily Paper Update"
RSS_DESCRIPTION = "Daily newly updated papers"

# 查询当天更新论文的 SQL：
# updated 形如 "2026-08-24"（或完整时间戳），取前 10 位即日期；
# updated 缺失（旧数据）时退回 published
_SQL_TODAY_PAPERS = """
    SELECT id, arxiv_id, title, authors, published, updated, abstract,
           arxiv_url, pdf_url, created_time, keyword
    FROM papers
    WHERE substr(COALESCE(NULLIF(updated, ''), published), 1, 10) = ?
    ORDER BY updated DESC
"""


def get_today_str():
    """返回当天日期字符串（如 2026-08-24），本地时区。"""
    return date.today().strftime("%Y-%m-%d")


def get_today_papers(today_str=None):
    """查询当天入库的论文列表。

    参数：
        today_str: 日期字符串 "YYYY-MM-DD"，缺省用当天日期

    返回：
        (today_str, papers) —— 论文为 list[dict]，字段与 _SQL_TODAY_PAPERS 对应
    """
    if today_str is None:
        today_str = get_today_str()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(_SQL_TODAY_PAPERS, (today_str,)).fetchall()

    conn.close()

    return today_str, [dict(r) for r in rows]


def _to_rfc822(raw_time):
    """把论文时间（YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS，UTC）转为 RSS 要求的 RFC 822 格式。

    例如：
        2026-08-24           -> Mon, 24 Aug 2026 00:00:00 +0000
        2026-08-24 05:33:36  -> Mon, 24 Aug 2026 05:33:36 +0000
    """
    text = str(raw_time or "").strip()
    # 纯日期补默认时分
    if len(text) == 10:
        text += " 00:00:00"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(text, fmt)
            dt = dt.replace(tzinfo=timezone.utc)
            return format_datetime(dt)
        except (TypeError, ValueError):
            continue
    # 异常数据兜底：用当前时间，避免整个 RSS 生成失败
    return format_datetime(datetime.now(timezone.utc))


def build_channel(base_url):
    """组装 RSS 频道元信息（<channel> 下的字段）。"""
    return {
        "title": RSS_TITLE,
        "link": base_url,
        "description": RSS_DESCRIPTION,
    }


def build_items(papers, site_base=None):
    """把数据库论文行转换为 RSS <item> 数据列表。

    参数：
        papers:     论文行（含 id / updated / keyword 等字段）
        site_base:  前端站点地址（如 http://localhost:5173），
                    提供时条目的 link 指向站内论文详情页 /paper/<id>

    返回：
        list[dict]，每项含 title / link / local_url / description / author /
        pubDate / guid / keyword / id
    """
    items = []
    for p in papers:
        # 站内论文详情页（前端 /paper/:id 路由），带 local_id 供 HTML 页面跳转
        local_id = p.get("id")
        local_url = f"{site_base}/paper/{local_id}" if site_base and local_id else ""

        # 站内地址优先（用户打开 RSS 直接进本地论文页），缺失时退回 arXiv 链接
        link = local_url or p.get("arxiv_url") or p.get("pdf_url") or ""

        # guid：优先用 arXiv 链接（稳定且唯一），缺失时用本地 id
        if p.get("arxiv_id"):
            guid = f"https://arxiv.org/abs/{p['arxiv_id']}"
        else:
            guid = str(local_id or "")

        items.append({
            "id": local_id,
            "title": p.get("title") or "",
            "link": link,
            "local_url": local_url,
            "description": p.get("abstract") or "",
            "author": p.get("authors") or "",
            "pubDate": _to_rfc822(p.get("updated") or p.get("published")),
            "guid": guid,
            "keyword": p.get("keyword") or "",
        })
    return items


def get_rss_info(base_url):
    """组装 /api/rss/info 的返回数据（不含 status，由路由层包装）。"""
    today_str = get_today_str()
    return {
        "rss_url": f"{base_url.rstrip('/')}/rss/feed",
        "rss_path": "/rss/feed",
        "title": RSS_TITLE,
        "description": RSS_DESCRIPTION,
        "last_update": today_str,
    }


def get_recommendations(per_category=3, site_base=None):
    """按领域随机抽取论文作为推荐（今天无更新论文时展示）。

    从全库论文中按 keyword 分组，每个领域随机取 per_category 篇
    （领域不足 per_category 篇时取全部），随机打散后返回。

    参数：
        per_category: 每个领域抽取的篇数
        site_base:    前端站点地址，透传给 build_items 生成站内链接

    返回：
        list[dict] —— 与 build_items 结构一致，且每项带 recommended=True
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT id, arxiv_id, title, authors, published, updated, abstract, "
        "arxiv_url, pdf_url, created_time, keyword "
        "FROM papers WHERE keyword IS NOT NULL AND keyword != ''"
    ).fetchall()
    conn.close()

    # 按领域分组
    by_category = {}
    for r in rows:
        by_category.setdefault(r["keyword"], []).append(r)

    # 每个领域随机抽 per_category 篇（sqlite3.Row 转 dict，build_items 按 dict 取值）
    import random

    picked = []
    for cat, papers in by_category.items():
        sample = [dict(r) for r in random.sample(papers, min(per_category, len(papers)))]
        picked.extend(sample)

    # 打散顺序，避免推荐列表总是按领域聚集排列
    random.shuffle(picked)

    # 复用 build_items 生成统一结构，再补 recommended 标记
    items = build_items(picked, site_base=site_base)
    for it in items:
        it["recommended"] = True
    return items
