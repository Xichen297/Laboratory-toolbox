import requests
import sqlite3
import os
import re
import time
import json
from tqdm import tqdm

# ============================
# 配置
# ============================

BASE_URL = "https://api.openalex.org"
API_KEY = ""
SOURCE_DB = r"db\papers.db"
PAPER_DIR = "paper"
SLEEP_TIME = 0.5

def fs_keyword(keyword):
    """将带空格的原始关键词转为文件系统用的下划线形式."""
    return (keyword or "").replace(' ', '_')
REQUEST_TIMEOUT = 30
BATCH_SIZE = 50


# ============================
# 请求封装
# ============================

def openalex_get(endpoint, params=None):
    if params is None:
        params = {}
    if API_KEY:
        params["api_key"] = API_KEY
    url = BASE_URL + endpoint
    try:
        r = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
        if r.status_code != 200:
            print(f"    API错误 ({r.status_code})")
            return None
        return r.json()
    except Exception as e:
        print(f"    请求异常: {e}")
        return None


# ============================
# 辅助函数
# ============================

def get_folder_name(title):
    name = re.sub(r'[\\/:*?"<>|]', '', title)
    return name[:200]


def extract_authors(paper):
    authors = [a["author"]["display_name"]
               for a in paper.get("authorships", [])]
    return ", ".join(authors)


def extract_venue(paper):
    loc = paper.get("primary_location") or {}
    source = loc.get("source") or {}
    return source.get("display_name", "")


def reconstruct_abstract(paper):
    inv = paper.get("abstract_inverted_index")
    if not inv:
        return ""
    words = [""] * (max(max(positions) for positions in inv.values()) + 1)
    for word, positions in inv.items():
        for pos in positions:
            words[pos] = word
    return " ".join(words)


# ============================
# 读取本地论文库
# ============================

def get_local_papers():
    conn = sqlite3.connect(SOURCE_DB)
    cur = conn.cursor()
    cur.execute("SELECT id, title, keyword FROM papers")
    papers = cur.fetchall()
    conn.close()
    return papers


# ============================
# OpenAlex API
# ============================

def search_paper(title):
    """根据标题搜索论文，返回最匹配的结果"""
    data = openalex_get("/works", {
        "search": title,
        "per_page": 10
    })
    if not data or len(data.get("results", [])) == 0:
        return None

    results = data["results"]
    best = None
    best_score = -1

    target = title.strip().lower()

    for paper in results:
        paper_title = (paper.get("title") or "").strip().lower()

        if paper_title == target:
            return paper

        score = 0
        for ch in target:
            if ch in paper_title:
                score += 1
        score = score / max(len(target), 1)

        length_ratio = min(len(paper_title), len(target)) / max(len(paper_title), len(target), 1)
        score += length_ratio * 0.3

        if score > best_score:
            best_score = score
            best = paper

    return best


def batch_get_papers(openalex_ids):
    """批量获取论文信息，返回 {id: paper} 字典"""
    if not openalex_ids:
        return {}
    result = {}
    for i in range(0, len(openalex_ids), BATCH_SIZE):
        batch = openalex_ids[i:i + BATCH_SIZE]
        id_list = "|".join([wid.split("/")[-1] for wid in batch])
        data = openalex_get("/works", {
            "filter": f"ids.openalex:{id_list}",
            "per_page": 200
        })
        if data:
            for paper in data.get("results", []):
                result[paper["id"]] = paper
        time.sleep(SLEEP_TIME)
    return result


def get_references(paper):
    """获取参考文献ID列表"""
    return paper.get("referenced_works", [])


def get_citations(paper_id):
    """获取引用列表（分页获取完整论文信息）"""
    wid = paper_id.split("/")[-1]
    all_results = []
    page = 1
    while True:
        data = openalex_get("/works", {
            "filter": f"cites:{wid}",
            "per_page": 200,
            "page": page
        })
        if not data or len(data.get("results", [])) == 0:
            break
        all_results.extend(data["results"])
        if len(data["results"]) < 200:
            break
        page += 1
        time.sleep(SLEEP_TIME)
    return all_results


def get_paper_info(paper):
    """提取论文基本信息"""
    return {
        "id": paper["id"],
        "title": paper.get("title", ""),
        "url": paper["id"],
        "year": paper.get("publication_year"),
        "doi": paper.get("doi"),
        "citation_count": paper.get("cited_by_count", 0),
        "authors": [a["author"]["display_name"]
                     for a in paper.get("authorships", [])]
    }


# ============================
# 构建 per-paper cite.db + citation_graph.json
# ============================

def build_all(paper_id, paper_title, oa_paper, keyword=""):
    folder = get_folder_name(paper_title)
    paper_dir = os.path.join(PAPER_DIR, fs_keyword(keyword), folder)

    if not os.path.isdir(paper_dir):
        print(f"    ! 文件夹不存在，跳过: {paper_dir}")
        return False

    oa_paper_id = oa_paper["id"]
    paper_info = get_paper_info(oa_paper)

    # ---- 获取 references（先拿ID列表，再批量拿元数据） ----
    ref_ids = get_references(oa_paper)
    print(f"    引用数: {len(ref_ids)}")
    ref_papers_map = batch_get_papers(ref_ids)

    # ---- 获取 citations（直接拿完整信息） ----
    cite_papers = get_citations(oa_paper_id)
    print(f"    被引数: {len(cite_papers)}")

    # ========================
    # 写入 cite.db
    # ========================
    cite_db_path = os.path.join(paper_dir, "cite_ref.db")

    conn = sqlite3.connect(cite_db_path)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS references_papers (
            paper_id TEXT PRIMARY KEY,
            title TEXT,
            year INTEGER,
            authors TEXT,
            venue TEXT,
            abstract TEXT,
            citation_count INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS citations_papers (
            paper_id TEXT PRIMARY KEY,
            title TEXT,
            year INTEGER,
            authors TEXT,
            venue TEXT,
            abstract TEXT,
            citation_count INTEGER
        )
    """)

    for ref_id in ref_ids:
        p = ref_papers_map.get(ref_id)
        if p:
            cur.execute("""
                INSERT OR REPLACE INTO references_papers
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                p["id"],
                p.get("title"),
                p.get("publication_year"),
                extract_authors(p),
                extract_venue(p),
                reconstruct_abstract(p),
                p.get("cited_by_count")
            ))
        else:
            cur.execute("""
                INSERT OR REPLACE INTO references_papers
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (ref_id, "", None, "", "", "", 0))

    for p in cite_papers:
        cur.execute("""
            INSERT OR REPLACE INTO citations_papers
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            p["id"],
            p.get("title"),
            p.get("publication_year"),
            extract_authors(p),
            extract_venue(p),
            reconstruct_abstract(p),
            p.get("cited_by_count")
        ))

    conn.commit()
    conn.close()

    # ========================
    # 写入 citation_graph.json
    # ========================
    graph = {
        "paper": paper_info,
        "references": [
            {
                "id": ref_id,
                "title": ref_papers_map[ref_id].get("title", ""),
                "url": ref_id
            }
            if ref_id in ref_papers_map else
            {
                "id": ref_id,
                "title": "",
                "url": ref_id
            }
            for ref_id in ref_ids
        ],
        "citations": [
            {
                "id": p["id"],
                "title": p.get("title", ""),
                "url": p["id"]
            }
            for p in cite_papers
        ]
    }

    graph_path = os.path.join(paper_dir, "citation_graph.json")
    with open(graph_path, "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=4, ensure_ascii=False)

    return True


# ============================
# 检查是否已生成
# ============================

def already_processed(paper_title, keyword=""):
    folder = get_folder_name(paper_title)
    folder_path = os.path.join(PAPER_DIR, fs_keyword(keyword), folder)
    cite_db = os.path.isfile(os.path.join(folder_path, "cite_ref.db"))
    graph = os.path.isfile(os.path.join(folder_path, "citation_graph.json"))
    return cite_db and graph


# ============================
# 主程序
# ============================

def func():
    papers = get_local_papers()
    print(f"本地论文: {len(papers)} 篇\n")

    for pid, title, keyword in tqdm(papers):
        print(f"\n[{pid}] {title[:80]}")

        if already_processed(title, keyword):
            print("    cite_ref.db + citation_graph.json 已存在，跳过")
            continue

        paper = search_paper(title)
        if paper is None:
            print("    OpenAlex 未找到")
            continue

        oa_id = paper["id"]
        print(f"    OpenAlex ID: {oa_id}")

        ok = build_all(pid, title, paper, keyword)
        if ok:
            print(f"    cite_ref.db + citation_graph.json 已保存")

    print("\n全部完成")

if __name__ == "__main__":
    func()
