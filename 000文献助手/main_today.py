# =========================
# main_today.py —— 可选的"只爬今天"版本
# =========================
# 在 main.py 基础上增加日期过滤开关，main.py 保持不动，两个脚本互不影响。
#   func() 中的 ONLY_TODAY = True  -> 每个关键词只下载今天发布的论文（增量更新）
#   func() 中的 ONLY_TODAY = False -> 行为与 main.py 完全一致（爬取所有相关论文）
# =========================

import urllib.request
import urllib.error
import urllib.parse
import feedparser
import os
import re
import time
import requests
from datetime import datetime, timezone, timedelta

from LLM_API import func as paper_analysis
from grobid_process import func as get_paper_md_xml

from my_function import build_cite_and_ref
from my_function import check_database
from my_function import (
    init_database,
    save_to_database,
    update_paper,
    get_paper_updated,
    get_all_papers,
    delete_paper
)

# =========================
# 时区配置（判定"今天"的标准）
# =========================
# arXiv 返回的 published 时间戳一律是 UTC 时区（形如 2026-08-24T17:33:36Z）。
# TIME_OFFSET_HOURS = 0 表示按 UTC 判定"今天"（与 arXiv 服务器日期一致）；
# 若希望按北京时间（UTC+8）判定"今天"，改为 8 即可。
TIME_OFFSET_HOURS = 0


def parse_published(date_str):
    # =========================
    # 解析 arXiv 发布时间
    # =========================
    # feedparser 给出的 published 形如 "2026-08-24T17:33:36Z"，
    # 去掉结尾 Z 后按固定格式解析，再标记为 UTC 时区，
    # 后续才能与当前时间做"是否今天"的比较。
    dt = datetime.strptime(date_str.rstrip("Z"), "%Y-%m-%dT%H:%M:%S")
    return dt.replace(tzinfo=timezone.utc)


def is_today(date_str, offset_hours=TIME_OFFSET_HOURS):
    # =========================
    # 判断论文是否今天发布
    # =========================
    # 把发布时间与当前时间都按 offset_hours 平移后比较"日期"是否相同，
    # 因此 offset_hours 就是时区偏移（0 = UTC，8 = 北京时间）。
    dt = parse_published(date_str) + timedelta(hours=offset_hours)
    now = datetime.now(timezone.utc) + timedelta(hours=offset_hours)
    return dt.date() == now.date()


def build_arxiv_url(query, start=0, max_results=25):
    # =========================
    # arXiv API Query 构造
    # =========================
    # Query 里的多词短语必须带双引号（如 '"LLM serving" AND network'），
    # 否则 arXiv 会把空格拆成多个词做 AND 匹配，召回会非常宽泛。
    # 这里对整段 query 做 URL 编码，search_query 使用 all: 字段前缀。
    encoded_query = urllib.parse.quote(query)

    return (
        "https://export.arxiv.org/api/query?"
        f"search_query=all:{encoded_query}"
        f"&start={start}"
        f"&max_results={max_results}"
        f"&sortBy=submittedDate"
        f"&sortOrder=descending"
    )


def get_papers(query, group_name, folder_name, only_today=False):
    # =========================
    # 用户配置
    # =========================

    max_results = 15

    # only_today 时扩大 API 单次查询量：
    # arXiv 结果按提交时间倒序排列，若只取 15 条，很可能被前几天
    # 的论文占满名额，导致今天发布的论文被截断取不到。
    api_max_results = max(max_results, 100) if only_today else max_results


    # =========================
    # 路径配置
    # =========================

    # 论文统一保存在大分区 paper/<group_dir>/<title> 下，
    # 不再按二级查询分区 folder_name 建立子目录。
    # 文件夹名用下划线安全形式（"AI DN" -> "AI_DN"），
    # 数据库 keyword 保留空格显示名（"AI DN"），
    # 后端 fs_keyword() 会把空格转回下划线来定位文件夹。
    group_dir = group_name.replace(' ', '_')

    base_dir = os.path.join("paper", group_dir)

    db_name = r"db\papers.db"

    db_keyword = group_name


    os.makedirs(
        base_dir,
        exist_ok=True
    )

    # =========================
    # 初始化数据库
    # =========================

    if not os.path.exists(db_name):

        init_database(
            db_name=db_name
        )


    # =========================
    # 文件夹名称
    # =========================


    def get_folder_name(title):

        name=re.sub(
            r'[\\/:*?"<>|]',
            '',
            title
        )


        return name[:200]


    # =========================
    # 下载PDF
    # =========================


    def download_pdf_with_retry(url, save_path, max_retries=3):
        headers = {
            "User-Agent": "Mozilla/5.0 (PaperScraper/1.0; mailto:your@email.com)"
        }
        for i in range(max_retries):
            try:
                print(f"    下载PDF {i+1}/{max_retries}")
                resp = requests.get(url, headers=headers, timeout=60, stream=True)
                resp.raise_for_status()
                with open(save_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                if os.path.getsize(save_path) > 0:
                    print("    ✓ PDF成功")
                    return True
            except Exception as e:
                print("    下载失败:", e)
                wait = 5 * (i + 1)
                print(f"    等待 {wait}s 后重试...")
                time.sleep(wait)
        return False



    # =========================
    # 清理异常数据库
    # =========================

    missing=[]

    for pid, title, kw in get_all_papers(db_name):


        folder = get_folder_name(title)

        paper_base = os.path.join("paper", kw) if kw else base_dir

        path = os.path.join(paper_base, folder)


        if not os.path.isdir(path):

            missing.append(pid)


    if missing:


        print(
            f"删除异常记录:{len(missing)}"
        )

        for pid in missing:


            delete_paper(
                pid,
                db_name
            )

    # =========================
    # 日志
    # =========================

    print(
        "=" * 40
    )

    print(
        f"研究方向: {group_name}"
    )

    print(
        f"二级分区: {folder_name}"
    )

    print(
        f"搜索 Query: {query}"
    )

    print(
        f"只爬今天: {only_today}"
    )

    print(
        "=" * 40
    )

    # =========================
    # arxiv查询
    # =========================

    url = build_arxiv_url(
        query,
        start=0,
        max_results=api_max_results
    )

    # arxiv API 带重试和退避
    headers = {
        "User-Agent": "Mozilla/5.0 (PaperScraper/1.0; mailto:your-email@example.com)"
    }

    xml = None
    max_api_retries = 5
    for attempt in range(max_api_retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            xml = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
            break
        except Exception as e:
            wait = min(2 ** (attempt + 2), 60)
            print(f"    arxiv API 尝试 {attempt+1}/{max_api_retries} 失败: {e}")
            print(f"    等待 {wait}s 后重试...")
            time.sleep(wait)
            continue

    if xml is None:
        print("arxiv 查询彻底失败，请检查网络或稍后再试")
        exit(1)

    feed=feedparser.parse(
        xml
    )

    print(
        f"[{group_name}] {query} -> {len(feed.entries)} papers"
    )

    # =========================
    # 过滤"今天"的论文（可选）
    # =========================
    # only_today=True 时，只保留 published 日期为今天的论文；
    # 今天没有新论文则直接跳过该关键词（不下载、不报错），
    # 只爬今天时上方已将 api_max_results 放大到 100，
    # 保证今天发布的论文不会被旧论文挤出前 15 条。
    if only_today:
        entries = [
            paper for paper in feed.entries
            if is_today(paper.published)
        ]
        print(
            f"  只爬今天: 共 {len(feed.entries)} 条结果，"
            f"其中今日论文 {len(entries)} 篇"
        )
        if not entries:
            print(
                f"  [跳过] {group_name} / {query} 今天没有新论文"
            )
            return
    else:
        entries = feed.entries

    # =========================
    # 主循环
    # =========================


    for i,paper in enumerate(entries):

        title=paper.title.strip()

        arxiv_id=paper.id.split("/")[-1]

        # 去掉版本号 v1/v2/...，保持与app.py一致
        arxiv_id = re.sub(r'v\d+$', '', arxiv_id)

        # =====================
        # 时间字段（published / updated）
        # =====================
        # 最近更新时间优先取 feedparser 的 updated 字段；
        # 若论文未被修改（published == updated）或缺少 updated 字段，
        # 则自动回退为 published 时间，保证两个字段展示一致
        published_time = str(paper.published)
        updated_time = getattr(paper, "updated", None)
        if updated_time is None or str(updated_time) == published_time:
            updated_time = published_time
        else:
            updated_time = str(updated_time)

        # =====================
        # 已存在检查 / arXiv 更新检查
        # =====================
        # 论文已存在时，比较 arXiv 的 updated 与数据库记录：
        #   - 数据库无 updated（上轮加字段前的旧数据）→ 视为有更新，走更新流程
        #   - arXiv updated 比数据库新 → 重新下载 PDF、重写 info.md、更新数据库
        #   - 已存在且无更新 → 跳过（避免重复下载/重复 GROBID/重复分析）
        # 注：两者均为同格式 ISO 时间字符串（如 2026-08-24T17:33:36Z），
        #     可直接按字符串比较大小判断先后。
        db_updated = get_paper_updated(
            arxiv_id,
            db_name
        )

        is_existing = db_updated is not None  # 数据库是否已有该论文

        need_update = (
            is_existing
            and (not db_updated or updated_time > db_updated)
        )

        if is_existing and not need_update:

            print(
                f"\n  [跳过] 已存在且无更新: {arxiv_id} {title[:60]}"
            )

            continue

        if need_update:

            print(
                f"\n  [更新] arXiv 有新版本: {arxiv_id} {title[:60]}"
            )

            print(
                f"    数据库 updated: {db_updated or '（旧数据，无记录）'}"
            )

            print(
                f"    arXiv  updated: {updated_time}"
            )

        pdf_url=""

        for link in paper.links:


            if link.type=="application/pdf":


                pdf_url=link.href

                break

        print(
            "\n",
            f"{i+1}/{len(entries)}",
            title
        )

        safe_title=get_folder_name(title)

        paper_dir=os.path.join(

            base_dir,

            safe_title

        )

        os.makedirs(
            paper_dir,
            exist_ok=True
        )


        # =====================
        # info.md
        # =====================
        # 新论文：不存在才生成；检测到更新的论文：强制重写（覆盖旧版）

        info_path=os.path.join(
        paper_dir,
        "info.md"
        )

        if not os.path.exists(info_path) or need_update:

            print(
                "    重写info.md" if need_update else "    生成info.md"
            )

            with open(
                info_path,
                "w",
                encoding="utf-8"
            ) as f:

                f.write(
                    f"# {title}\n\n"
                    f"**ArXiv ID:** {arxiv_id}\n\n"
                    f"**Authors:** {', '.join(a.name for a in paper.authors)}\n\n"
                    f"**Published:** {published_time}\n\n"
                    f"**Updated:** {updated_time}\n\n"
                    f"**URL:** {paper.link}\n\n"
                    f"**PDF:** {pdf_url}\n\n"
                    f"## Abstract\n\n"
                    f"{paper.summary}\n"
                )


        # =====================
        # 下载PDF
        # =====================

        pdf_path=os.path.join(

            paper_dir,

            "paper.pdf"

        )


        if need_update or not os.path.exists(pdf_path):

            print(
                "    下载PDF（覆盖旧版）" if need_update else "    下载PDF"
            )

            # 更新场景下 PDF 下载失败则不更新数据库，保持原状，下次运行再试
            if not download_pdf_with_retry(
                pdf_url,
                pdf_path
            ):
                continue

        else:

            print(
                "    PDF已存在"
            )



        # =====================
        # 保存 / 更新数据库
        # =====================
        # 新论文走 INSERT（save_to_database）；
        # 检测到更新的论文走 UPDATE（update_paper），
        # 保持 id 不变，避免影响其他依赖 id 的记录。

        if need_update:

            update_paper(

                paper,

                arxiv_id,

                pdf_url,

                db_name,

                db_keyword,  # 大分区名（如 "AI_DN"），用于前端显示

                updated_time  # 最近更新时间，与 info.md 保持一致

            )

        else:

            save_to_database(

                paper,

                arxiv_id,

                pdf_url,

                db_name,

                db_keyword,  # 大分区名（如 "AI_DN"），用于前端显示

                updated_time,  # 最近更新时间，与 info.md 保持一致

                status="active"

            )


        # arxiv 限流: 批量请求建议间隔 5-10s
        time.sleep(6)


    print(
        "\n===================="
    )

    print(
        f"研究方向 {group_name} / {query} 处理完成"
    )

    print(
        "===================="
    )


def func():

    # =========================
    # 用户配置（开关）
    # =========================
    # True  = 每个关键词只爬取"今天"发布的论文（日常增量更新推荐）
    # False = 爬取所有相关论文（与 main.py 行为一致）
    ONLY_TODAY = True

    SEARCH_GROUPS = {
        "AI DN": [
            ('"AI data center networking"', "ai_data_center_networking"),
            ('"AI cluster networking"', "ai_cluster_networking"),
            ('"AI networking" AND "LLM"', "ai_networking_llm"),
            ('"LLM serving" AND network', "llm_serving_network"),
            ('"distributed LLM serving"', "distributed_llm_serving"),
            ('"LLM inference" AND network', "llm_inference_network"),
            ('"inference offloading" AND LLM', "inference_offloading_llm"),
            ('"model caching" AND LLM', "model_caching_llm"),
        ],

        "AI WAN": [
            ('"geo-distributed AI"', "geo_distributed_ai"),
            ('"geo-distributed inference"', "geo_distributed_inference"),
            ('"geo-distributed training"', "geo_distributed_training"),
            ('"cross-datacenter AI"', "cross_datacenter_ai"),
            ('"cross-datacenter inference"', "cross_datacenter_inference"),
            ('"cross-region LLM"', "cross_region_llm"),
            ('"WAN" AND "LLM serving"', "wan_llm_serving"),
            ('"long-haul RDMA"', "long_haul_rdma"),
        ],

        "KV CACHE": [
            ('"KV cache" AND LLM', "kv_cache_llm"),
            ('"KV cache management"', "kv_cache_management"),
            ('"KV cache compression"', "kv_cache_compression"),
            ('"KV cache offloading"', "kv_cache_offloading"),
            ('"KV cache transfer"', "kv_cache_transfer"),
            ('"KV cache sharing"', "kv_cache_sharing"),
            ('"remote KV cache"', "remote_kv_cache"),
            ('"prefill decode disaggregation"', "prefill_decode_disaggregation"),
        ],
    }

    for group_name, search_items in SEARCH_GROUPS.items():

        for query, folder_name in search_items:
            # 逻辑已修改，文献不存放在query内，文献直接存在group name里
            get_papers(
                query=query,
                group_name=group_name,
                folder_name=folder_name,
                only_today=ONLY_TODAY
            )

            # 避免 arXiv API 请求过快
            time.sleep(8)



if __name__=='__main__':
    func()
    get_paper_md_xml()
    build_cite_and_ref() # 根据本地的paper.db文件建立 cite : paper : ref 关系网 （该项作为扩展项单独列出，可删除）
    paper_analysis()     # 根据已有论文进行论文分析
    check_database()
