"""
论文规则关键词初筛
=================
扫描 paper/ 目录下所有论文，读取 info.md（标题 + 摘要），
基于规则关键词匹配计算相关度分数，结果保存为 rule_filter.json。

不调用 LLM，纯粹基于关键词规则。
"""

import os
import json
import re
import argparse

# ============================
# 关键词配置（可直接修改扩充）
# ============================

KEYWORDS = {
    "AI": [
        "LLM",
        "Large Language Model",
        "Large Language Models",
        "Transformer",
        "Generative AI",
        "Foundation Model",
        "Foundation Models",
        "Agent",
        "AI Agent",
        "RAG",
        "Retrieval-Augmented Generation",
        "Prompt",
        "Prompt Engineering",
        "Reinforcement Learning",
        "Reinforcement Learning from Human Feedback",
        "RLHF",
        "Diffusion Model",
        "Diffusion Models",
        "Deep Learning",
        "Neural Network",
        "Neural Networks",
        "GPT",
        "ChatGPT",
        "BERT",
        "Attention Mechanism",
        "Self-Attention",
        "Multi-Head Attention",
        "Zero-Shot",
        "Few-Shot",
        "In-Context Learning",
        "Chain-of-Thought",
        "COT",
        "Mixture of Experts",
        "MoE",
    ],

    "AI Infra": [
        "AI Infrastructure",
        "AI Infra",
        "Inference",
        "Training",
        "Serving",
        "GPU",
        "NPU",
        "CUDA",
        "Kernel",
        "Operator",
        "AI Accelerator",
        "Model Parallelism",
        "Tensor Parallelism",
        "Pipeline Parallelism",
        "KV Cache",
        "PagedAttention",
        "Quantization",
        "Model Compression",
        "Distributed Training",
        "Distributed Inference",
        "FlashAttention",
        "Memory Optimization",
        "Latency",
        "Throughput",
        "Batch Size",
        "Mixed Precision",
        "FP16",
        "FP8",
        "INT8",
        "INT4",
        "Sparsity",
        "Pruning",
        "Knowledge Distillation",
    ],

    "通信": [
        "Wireless",
        "5G",
        "6G",
        "MIMO",
        "Massive MIMO",
        "OFDM",
        "Cell-Free",
        "Cell-free",
        "Beamforming",
        "Resource Allocation",
        "Power Allocation",
        "Power Control",
        "UAV",
        "RIS",
        "Reconfigurable Intelligent Surface",
        "Intelligent Reflecting Surface",
        "Channel Estimation",
        "Spectral Efficiency",
        "Energy Efficiency",
        "URLLC",
        "mMTC",
        "eMBB",
        "NOMA",
        "Millimeter Wave",
        "mmWave",
        "Terahertz",
        "Small Cell",
        "Small Cells",
        "Ultra-Dense Network",
        "UDN",
    ],


}

# ============================
# 路径配置
# ============================

PAPER_ROOT = "paper"

# ============================
# 解析 info.md
# ============================


def parse_info_md(path):
    """从 info.md 中提取标题和摘要"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    title = ""
    abstract = ""

    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        title = m.group(1).strip()

    m = re.search(r"## Abstract\s*\n+(.+?)(?=\n##|\Z)", text, re.DOTALL)
    if m:
        abstract = m.group(1).strip()

    return title, abstract


# ============================
# 关键词匹配
# ============================


def check_keyword_match(keyword, text):
    """
    检查关键词是否在文本中出现（不区分大小写，整词/短语匹配）。
    对多词短语做子串匹配，对单词做单词边界匹配。
    """
    text_lower = text.lower()
    kw_lower = keyword.lower()

    # 多词短语：做子串匹配
    if " " in kw_lower:
        return kw_lower in text_lower

    # 单词：做单词边界匹配
    pattern = r"(?<![a-zA-Z])" + re.escape(kw_lower) + r"(?![a-zA-Z])"
    return bool(re.search(pattern, text_lower))


def match_keywords(title, abstract):
    """
    在标题和摘要中匹配关键词（矢量计分）。
    每个不同关键词只要在标题或摘要中出现，该类别维度 +1。
    返回:
        categories: {类别: {"score": int, "matched_keywords": [str]}}
        all_matched: [str]  所有命中关键词
        total_score: int    所有类别命中关键词总数
        vector_score: [int] 各类别命中关键词数（与 KEYWORDS 顺序一致）
    """
    text = title + " " + abstract
    categories = {}
    all_matched_set = set()
    vector_score = []

    for category, kw_list in KEYWORDS.items():
        cat_matched = []

        for kw in kw_list:
            if check_keyword_match(kw, text):
                cat_matched.append(kw)
                all_matched_set.add(kw)

        categories[category] = {
            "score": len(cat_matched),
            "matched_keywords": cat_matched,
        }
        vector_score.append(len(cat_matched))

    all_matched = sorted(all_matched_set)
    total_score = sum(vector_score)

    return categories, all_matched, total_score, vector_score


# ============================
# 相关度判断
# ============================


def judge_relevance(score):
    """根据总分返回相关度标签"""
    if score == 0:
        return "不相关"
    elif score <= 2:
        return "低"
    elif score <= 5:
        return "中"
    else:
        return "高"


# ============================
# 主要类别
# ============================


def get_primary_category(categories):
    """取最高分类别的名称，同分取第一个"""
    best_cat = None
    best_score = -1
    for cat, info in categories.items():
        if info["score"] > best_score:
            best_score = info["score"]
            best_cat = cat
    return best_cat if best_score > 0 else "未分类"


# ============================
# 扫描论文目录
# ============================


def scan_papers(root):
    """扫描所有包含 info.md 的论文目录"""
    papers = []
    if not os.path.isdir(root):
        return papers

    for dirpath, dirnames, filenames in os.walk(root):
        if "info.md" not in filenames:
            continue
        info_path = os.path.join(dirpath, "info.md")
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        keyword = rel.rsplit("/", 1)[0] if "/" in rel else ""
        papers.append({
            "keyword": keyword,
            "name": os.path.basename(dirpath),
            "dir": dirpath,
            "info": info_path,
            "out": os.path.join(dirpath, "rule_filter.json"),
        })
    return papers


# ============================
# 主处理逻辑
# ============================


def run(force=False):
    papers = scan_papers(PAPER_ROOT)

    if not papers:
        print("未在 paper/ 目录下找到任何论文")
        return

    print(f"扫描到 {len(papers)} 篇论文\n")

    processed = 0
    skipped = 0
    failed = 0

    for i, p in enumerate(papers):
        tag = f"[{i+1}/{len(papers)}]"

        # 跳过已有结果（非 force 模式）
        if os.path.exists(p["out"]) and not force:
            skipped += 1
            continue

        try:
            title, abstract = parse_info_md(p["info"])

            if not title:
                print(f"{tag} {p['keyword']}/{p['name'][:60]}")
                print("  [FAIL] 无法解析标题，跳过\n")
                failed += 1
                continue

            if not abstract:
                print(f"{tag} {p['keyword']}/{p['name'][:60]}")
                print("  标题：" + title[:80])
                print("  [WARN] Abstract 为空，仅用标题匹配\n")

            categories, all_matched, total_score, vector_score = match_keywords(
                title, abstract
            )
            relevance = judge_relevance(total_score)
            primary = get_primary_category(categories)

            # 构建输出
            result = {
                "title": title,
                "rule_score": total_score,
                "vector_score": vector_score,
                "relevance": relevance,
                "primary_category": primary,
                "categories": categories,
                "matched_keywords": all_matched,
            }

            with open(p["out"], "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            # 日志输出
            print(f"{tag} {p['keyword']}/{p['name'][:60]}")
            print(f"  标题：{title[:80]}")
            if all_matched:
                print(f"  命中关键词：{', '.join(all_matched)}")
            else:
                print(f"  命中关键词：无")
            print(f"  rule_score：{total_score}")
            print(f"  vector_score：{vector_score}")
            print(f"  相关度：{relevance}")
            print(f"  主要方向：{primary}")
            print(f"  [OK] 已保存 {p['out']}\n")

            processed += 1

        except Exception as e:
            print(f"{tag} {p['keyword']}/{p['name'][:60]}")
            print(f"  [FAIL] 失败: {e}\n")
            failed += 1

    print("=" * 50)
    print(f"完成: 处理 {processed} | 跳过 {skipped} | 失败 {failed}")


# ============================
# 入口
# ============================

def func():
    parser = argparse.ArgumentParser(description="论文规则关键词初筛")
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重新处理所有论文，覆盖已有的 rule_filter.json",
    )
    args = parser.parse_args()
    run(force=args.force)


if __name__ == "__main__":
    func()
