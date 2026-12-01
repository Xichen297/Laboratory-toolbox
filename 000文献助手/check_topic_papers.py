"""
论文主题符合性检查脚本
======================
扫描 paper/<主题>/ 下每一篇论文，读取 info.md（标题 + 摘要），
按「规则关键词」判断论文是否真的属于它所在的主题文件夹。

判定为「不符合主题」的论文会被删除：
  1. 删除数据库 db/papers.db 中对应记录（按 arxiv_id，缺失时按标题）
  2. 删除整个论文文件夹（info.md / paper.pdf / paper.md / rule_filter.json /
     analysis.json / final_label.json / radar.png 等一并清除）
  3. 重建全文搜索索引 papers_fts

用法：
    python check_topic_papers.py                 # 直接删除不符合的论文
    python check_topic_papers.py --dry-run       # 只预览，不删除
    python check_topic_papers.py --topic AI_DN   # 只检查某个主题

判定结果会同时打印到控制台，并写入 check_topic_cleanup_report.json。
"""

import os
import re
import json
import shutil
import sqlite3
import argparse

# ============================
# 路径配置
# ============================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PAPER_ROOT = os.path.join(BASE_DIR, "paper")
DB_PATH = os.path.join(BASE_DIR, "db", "papers.db")
REPORT_PATH = os.path.join(BASE_DIR, "check_topic_cleanup_report.json")

# 扫描时跳过的文件夹名（与 Back-end.py 的 SKIP_FOLDERS 保持一致）
SKIP_FOLDERS = {"00download-fail"}

# 至少命中多少个关键词才算「符合主题」（一般保持 1）
MIN_MATCHES = 1

# ============================
# 主题关键词定义（按推断口径，可自行增删）
# 匹配规则：
#   - 多词短语：子串匹配（不区分大小写）
#   - 单个单词：单词边界匹配（不区分大小写），避免误命中
# ============================

TOPIC_KEYWORDS = {
    "AI_DN": [
        # AI 数据中心网络（数据中心网络 + 面向 AI 训练/推理的集群网络）
        "data center", "datacenter", "data-center",
        "data center network", "dcn",
        "collective communication", "all-reduce", "allreduce", "all-gather", "allgather",
        "gpu cluster", "gpu interconnect", "nvlink", "infiniband", "interconnect",
        "smartnic", "network interface", "nic",
        "rdma", "remote direct memory access",
        "inter-node", "inter-gpu", "inter-server", "inter-dc",
        "distributed training", "distributed inference", "distributed serving", "distributed llm",
        "data parallelism", "tensor parallelism", "pipeline parallelism", "model parallelism",
        "flow scheduling", "traffic scheduling", "load balancing", "load balance",
        "network topology", "topology",
        "congestion control", "traffic engineering", "network optimization",
        "programmable switch", "switch", "switching", "p4", "sdn",
        "in-network computing", "data plane", "control plane",
        "fat-tree", "leaf-spine", "clos",
        "incast", "microburst",
    ],
    "AI_WAN": [
        # AI 广域网
        "wide area network", "wide-area network", "wan",
        "wide area", "wide-area",
        "sd-wan", "software-defined wan", "software defined wan",
        "inter-datacenter", "inter data center", "inter-dc", "geo-distributed",
        "backbone", "mpls", "bgp", "traffic engineering",
    ],
    "Cell-Free": [
        # 无蜂窝大规模 MIMO
        "cell-free", "cell free", "cellfree",
        "massive mimo", "mimo",
        "access point", "access points", "aps",
        "fronthaul", "radio strip",
        "distributed antenna", "user-centric", "scalable cell-free",
        "pilot contamination", "channel estimation",
        "spectral efficiency", "energy efficiency", "power allocation",
    ],
    "Diffusion_Model": [
        # 扩散模型
        "diffusion model", "diffusion models",
        "denoising diffusion", "ddpm", "ddim",
        "score-based generative", "score matching",
        "latent diffusion", "stable diffusion",
        "reverse diffusion", "diffusion probabilistic",
        "noise schedule", "guidance", "generative model",
    ],
    "Graph_Neural_Network": [
        # 图神经网络
        "graph neural network", "graph neural networks", "gnn",
        "graph convolution", "graph convolutional", "gcn",
        "graph attention", "gat",
        "graph representation", "node embedding", "graph embedding",
        "message passing", "graph learning",
        "graph transformer", "spatial-temporal graph",
    ],
    "KV_CACHE": [
        # KV 缓存 / LLM 推理
        "kv cache", "kv-cache", "key-value cache", "key value cache",
        "pagedattention", "vllm",
        "llm inference", "llm serving", "large language model",
        "prefill", "decode", "decoding", "token generation",
        "attention cache", "cache eviction", "cache management",
        "speculative decoding", "continuous batching", "disaggregated",
        "memory management",
    ],
    # electron 是例程，不在检查范围内（不删除）。如需检查，取消注释并补全关键词。
}


# ============================
# 解析 info.md（与 Back-end.py 保持一致）
# ============================

def normalize_arxiv_id(raw):
    """去掉版本后缀和空白。"""
    if not raw:
        return None
    return re.sub(r"v\d+$", "", raw.strip())


def parse_info_md(path):
    """从 info.md 提取 (title, abstract, arxiv_id)。"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    title = ""
    abstract = ""
    arxiv_id = None

    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        title = m.group(1).strip()

    # **ArXiv ID:** 2608.12309
    for m in re.finditer(r"^\*\*(.+?):\*\*\s*(.*)$", text, re.MULTILINE):
        key = m.group(1).strip()
        value = m.group(2).strip()
        if key == "ArXiv ID":
            arxiv_id = normalize_arxiv_id(value)

    m = re.search(r"^##\s+Abstract\s*\n+(.*)", text, re.MULTILINE | re.DOTALL)
    if m:
        abstract = m.group(1).strip()

    return title, abstract, arxiv_id


# ============================
# 关键词匹配
# ============================

def check_keyword_match(keyword, text):
    """多词短语子串匹配；单词做单词边界匹配。"""
    text_lower = text.lower()
    kw_lower = keyword.lower()

    if " " in kw_lower or "-" in kw_lower:
        return kw_lower in text_lower

    pattern = r"(?<![a-zA-Z0-9])" + re.escape(kw_lower) + r"(?![a-zA-Z0-9])"
    return bool(re.search(pattern, text_lower))


def match_topic(topic, title, abstract):
    """返回命中的关键词列表。"""
    keywords = TOPIC_KEYWORDS.get(topic, [])
    text = title + " " + abstract
    matched = [kw for kw in keywords if check_keyword_match(kw, text)]
    return matched


# ============================
# 扫描论文目录
# ============================

def scan_papers(root):
    """扫描所有含 info.md 的论文目录，返回 [{topic, name, dir, info}]。"""
    papers = []
    if not os.path.isdir(root):
        return papers

    for dirpath, dirnames, filenames in os.walk(root, topdown=True):
        dirnames[:] = [d for d in dirnames if d not in SKIP_FOLDERS]
        if "info.md" not in filenames:
            continue

        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        if rel == ".":
            continue

        topic = rel.split("/")[0]  # 顶层文件夹即主题
        papers.append({
            "topic": topic,
            "name": os.path.basename(dirpath),
            "dir": dirpath,
            "info": os.path.join(dirpath, "info.md"),
        })
    return papers


# ============================
# 删除逻辑
# ============================

def delete_from_db(conn, arxiv_id, title, folder_name):
    """按 arxiv_id（缺失时按标题）删除数据库记录，返回删除条数。"""
    if arxiv_id:
        cur = conn.execute("DELETE FROM papers WHERE arxiv_id=?", (arxiv_id,))
        if cur.rowcount:
            return cur.rowcount

    for t in (title, folder_name):
        if t:
            cur = conn.execute("DELETE FROM papers WHERE title=?", (t,))
            if cur.rowcount:
                return cur.rowcount
    return 0


def rebuild_fts(conn):
    """如果 papers_fts 表存在，重建全文索引。"""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='papers_fts'"
    ).fetchone()
    if row:
        conn.execute("INSERT INTO papers_fts(papers_fts) VALUES('rebuild')")


# ============================
# 主流程
# ============================

def main():
    parser = argparse.ArgumentParser(description="检查每篇论文是否符合所在主题，删除不符合者")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不删除")
    parser.add_argument("--topic", default=None, help="只检查指定主题，如 AI_DN")
    args = parser.parse_args()

    papers = scan_papers(PAPER_ROOT)
    if not papers:
        print("未在 paper/ 目录下找到任何论文")
        return

    if args.topic:
        papers = [p for p in papers if p["topic"] == args.topic]
        if not papers:
            print(f"主题 {args.topic} 下没有论文")
            return

    unknown_topics = sorted({p["topic"] for p in papers if p["topic"] not in TOPIC_KEYWORDS})
    if unknown_topics:
        print("以下主题未在 TOPIC_KEYWORDS 中定义，将跳过（不会删除）：")
        for t in unknown_topics:
            print(f"  - {t}")
        papers = [p for p in papers if p["topic"] in TOPIC_KEYWORDS]

    print(f"共检查 {len(papers)} 篇论文" + ("（dry-run 模式，不会删除）" if args.dry_run else ""))
    print("=" * 70)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    kept = []
    deleted = []
    skipped = []

    for i, p in enumerate(papers):
        tag = f"[{i+1}/{len(papers)}]"
        try:
            title, abstract, arxiv_id = parse_info_md(p["info"])

            if not title:
                skipped.append({**p, "reason": "无法解析标题"})
                print(f"{tag} {p['topic']}/{p['name'][:60]}  [跳过] 无法解析标题")
                continue

            matched = match_topic(p["topic"], title, abstract)

            if len(matched) >= MIN_MATCHES:
                kept.append({**p, "title": title, "matched": matched})
                print(f"{tag} {p['topic']}/{p['name'][:60]}  [保留] 命中: {', '.join(matched[:5])}")
            else:
                # 不符合主题 → 删除
                record = {
                    "topic": p["topic"],
                    "name": p["name"],
                    "dir": p["dir"],
                    "title": title,
                    "arxiv_id": arxiv_id,
                    "matched": matched,
                }
                if args.dry_run:
                    deleted.append(record)
                    print(f"{tag} {p['topic']}/{p['name'][:60]}  [将删除(dry-run)] 无命中关键词")
                else:
                    db_deleted = delete_from_db(conn, arxiv_id, title, p["name"])
                    shutil.rmtree(p["dir"], ignore_errors=True)
                    record["db_deleted"] = db_deleted
                    deleted.append(record)
                    print(f"{tag} {p['topic']}/{p['name'][:60]}  [已删除] 无命中关键词 (DB {db_deleted} 条)")
        except Exception as e:
            skipped.append({**p, "reason": str(e)})
            print(f"{tag} {p['topic']}/{p['name'][:60]}  [跳过] 出错: {e}")

    if not args.dry_run:
        rebuild_fts(conn)
        conn.commit()
    conn.close()

    print("=" * 70)
    print(f"完成：保留 {len(kept)} | 删除 {len(deleted)} | 跳过 {len(skipped)}")

    report = {
        "dry_run": args.dry_run,
        "summary": {
            "checked": len(papers),
            "kept": len(kept),
            "deleted": len(deleted),
            "skipped": len(skipped),
        },
        "deleted": deleted,
        "kept": [
            {"topic": p["topic"], "name": p["name"], "title": p["title"], "matched": p["matched"]}
            for p in kept
        ],
        "skipped": skipped,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"报告已写入：{REPORT_PATH}")


if __name__ == "__main__":
    main()
