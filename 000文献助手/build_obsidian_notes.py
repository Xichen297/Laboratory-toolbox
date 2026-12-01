# =========================
# Obsidian 论文笔记生成器
# =========================
# 遍历 paper/ 目录，为每篇论文在 Obsidian笔记/ 下生成一篇笔记，
# 包含 frontmatter 元数据、摘要、LLM 分析（若有）、引用双向链接、附件链接。
#
# 用法：
#   python build_obsidian_notes.py            # 正式生成（幂等，可重复运行）
#   python build_obsidian_notes.py --dry-run  # 只统计不写文件
# =========================

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

from my_function.check_db import parse_info_md

# 工程根目录（以脚本位置为准，不依赖 cwd）
PROJECT_ROOT = Path(__file__).parent
PAPER_DIR = PROJECT_ROOT / "paper"
VAULT_DIR = PROJECT_ROOT / "Obsidian笔记"

# Windows 文件名非法字符 → 全角替换
_FILENAME_MAP = {
    "\\": "＼",
    "/": "／",
    ":": "：",
    "*": "＊",
    "?": "？",
    '"': "＂",
    "<": "＜",
    ">": "＞",
    "|": "｜",
}

# References 中库外悬空链接的数量上限（防异常数据撑爆笔记）
MAX_DANGLING_LINKS = 200


def sanitize_filename(title):
    """净化标题为合法的 Obsidian 笔记文件名（保留 $ ^ 等合法字符）"""
    return re.sub(r'[\\/:*?"<>|]', lambda m: _FILENAME_MAP[m.group()], title)


def normalize_title(title):
    """标题归一化：小写 + 去标点 + 压缩空白，用于模糊匹配"""
    t = title.lower()
    t = re.sub(r"[^\w$^]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def build_local_index():
    """
    遍历 paper/ 建本地论文索引

    返回:
        {归一化标题: {group, note_name, arxiv_id, paper_dir}}
    按 arxiv_id 去重（同一论文出现在多个分组时保留先扫到者）
    """
    index = {}
    seen_arxiv = {}

    for group in sorted(os.listdir(PAPER_DIR)):
        group_dir = PAPER_DIR / group
        if not group_dir.is_dir():
            continue

        for folder in sorted(os.listdir(group_dir)):
            paper_dir = group_dir / folder
            if not paper_dir.is_dir():
                continue

            meta = parse_info_md(paper_dir / "info.md")
            if not meta or not meta.get("title"):
                print(f"  [跳过] 无 info.md 或标题: {paper_dir}")
                continue

            title = meta["title"]
            arxiv_id = meta.get("arxiv_id", "")

            # 同一论文跨分组去重（如 arxiv_id 2606.29986 同时存在于 AI_DN 和 KV_CACHE）
            if arxiv_id:
                if arxiv_id in seen_arxiv:
                    print(f"  [警告] arxiv_id {arxiv_id} 重复: {title}（保留 {seen_arxiv[arxiv_id]}）")
                    continue
                seen_arxiv[arxiv_id] = title

            entry = {
                "group": group,
                "note_name": sanitize_filename(title),
                "arxiv_id": arxiv_id,
                "paper_dir": paper_dir,
            }

            key = normalize_title(title)
            if key in index:
                print(f"  [警告] 归一化标题冲突: {title}")
            index[key] = entry

    return index


def match_local(citation_title, index):
    """
    把引用标题匹配到本地论文，返回索引条目；未命中返回 None

    匹配顺序：精确归一化 → 双向包含（取长度最接近者）→ difflib 近似
    """
    nt = normalize_title(citation_title)
    if not nt:
        return None

    if nt in index:
        return index[nt]

    # 双向包含匹配：防止单词尾字母差异（如 System/Systems），选长度最接近的
    candidates = []
    for key, entry in index.items():
        if nt in key or key in nt:
            candidates.append((abs(len(key) - len(nt)), entry))
    if candidates:
        candidates.sort(key=lambda x: x[0])
        return candidates[0][1]

    # 近似匹配
    keys = list(index.keys())
    best = difflib.get_close_matches(nt, keys, n=1, cutoff=0.85)
    if best:
        return index[best[0]]

    return None


def link_title(citation_title, index):
    """
    生成引用链接：
        本地库内 → [[Group/NoteName]]（全路径消除跨组重名歧义）
        库外 → 悬空 [[标题]]
    """
    entry = match_local(citation_title, index)
    if entry:
        return f"[[{entry['group']}/{entry['note_name']}]]"
    return f"[[{citation_title}]]"


def read_json(paper_dir, filename):
    """容错读取 json 文件，缺失或损坏返回 None"""
    path = paper_dir / filename
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"  [警告] 读取 {filename} 失败: {e}")
        return None


def compute_rel_path(note_path, target_path):
    """笔记指向目标文件的相对链接（/ 分隔，空格转 %20）"""
    rel = os.path.relpath(target_path, os.path.dirname(note_path))
    rel = rel.replace("\\", "/")
    rel = rel.replace(" ", "%20")
    return rel


def _pick(obj, *keys):
    """逐键取值，返回第一个非空字符串"""
    for key in keys:
        v = obj.get(key)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def render_frontmatter(meta):
    """YAML frontmatter（字符串字段用 json.dumps 保证引号安全）"""
    lines = ["---"]
    fields = [
        ("title", meta.get("title", "")),
        ("arxiv_id", meta.get("arxiv_id", "")),
        ("authors", meta.get("authors", "")),
        ("published", meta.get("published", "")),
        ("url", meta.get("arxiv_url", "")),
        ("pdf", meta.get("pdf_url", "")),
        ("group", meta["group"]),
    ]
    for key, value in fields:
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.append(f"tags: {json.dumps(['paper', meta['group']], ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines)


def render_analysis(analysis, index):
    """渲染 LLM 分析摘要（逐键判空，缺失跳过）"""
    parts = []

    overview = analysis.get("论文概述") or {}
    s = _pick(overview, "一句话总结")
    if s:
        parts.append(f"**一句话总结**：{s}")
    s = _pick(overview, "核心问题")
    if s:
        parts.append(f"**核心问题**：{s}")

    innov = analysis.get("创新点")
    if isinstance(innov, list) and innov:
        items = []
        for it in innov:
            if isinstance(it, dict):
                name = _pick(it, "名称")
                detail = _pick(it, "详细说明")
                if name:
                    items.append(f"- **{name}**：{detail}")
        if items:
            parts.append("### 创新点\n" + "\n".join(items))

    experiment = analysis.get("实验分析") or {}
    s = _pick(experiment, "主要结果")
    if s:
        parts.append(f"**主要结果**：{s}")
    s = _pick(experiment, "实验结论")
    if s:
        parts.append(f"**实验结论**：{s}")

    value = analysis.get("科研价值评价") or {}
    s = _pick(value, "技术贡献")
    if s:
        parts.append(f"**技术贡献**：{s}")
    s = _pick(value, "未来方向")
    if s:
        parts.append(f"**未来方向**：{s}")

    s = _pick(analysis, "扩展思考")
    if s:
        parts.append(f"**扩展思考**：{s}")

    return parts


def render_citations(paper_dir, index):
    """渲染引用/被引双向链接（来自 citation_graph.json）"""
    graph = read_json(paper_dir, "citation_graph.json")
    if not graph:
        return ["## References（参考文献）\n\n> 暂无引用数据（citation_graph.json 未生成）"], None

    refs = graph.get("references") or []
    cits = graph.get("citations") or []
    dangling = {"references": 0, "citations": 0}
    parts = []

    # References：库内链接 + 悬空链接都保留，但设上限防止异常数据（如千条级综述）撑爆笔记
    if refs:
        lines = []
        local_count = 0
        for i, r in enumerate(refs, 1):
            title = (r.get("title") or "").strip()
            if not title:
                continue
            if match_local(title, index) is None:
                dangling["references"] += 1
                if len(lines) - local_count >= MAX_DANGLING_LINKS:
                    continue
            else:
                local_count += 1
            lines.append(f"{i}. {link_title(title, index)}")
        if lines:
            parts.append("## References（参考文献）\n" + "\n".join(lines))
        if dangling["references"] > MAX_DANGLING_LINKS:
            parts.append(
                f"> 另有 {dangling['references'] - MAX_DANGLING_LINKS} 条库外参考文献未列出"
            )

    # Cited By：只列本地库内的（真实链接），库外的只计数，避免上万条悬空链接淹没图谱
    if cits:
        lines = []
        local_count = 0
        for i, c in enumerate(cits, 1):
            title = (c.get("title") or "").strip()
            if not title:
                continue
            if match_local(title, index) is None:
                dangling["citations"] += 1
                continue
            local_count += 1
            lines.append(f"{i}. {link_title(title, index)}")
        if lines:
            parts.append("## Cited By（被引文献）\n" + "\n".join(lines))
        if dangling["citations"] > 0:
            parts.append(f"> 另有 {dangling['citations']} 篇库外文献引用本文（未收录）")

    return parts, dangling


def render_note(entry, index):
    """拼装单篇笔记的完整 markdown"""
    meta = parse_info_md(entry["paper_dir"] / "info.md")
    meta["group"] = entry["group"]

    parts = [render_frontmatter(meta), f"# {meta['title']}"]

    # 摘要
    if meta.get("abstract"):
        parts.append(f"## 摘要\n\n{meta['abstract']}")

    # LLM 分析摘要
    analysis = read_json(entry["paper_dir"], "analysis.json")
    if analysis:
        body = render_analysis(analysis, index)
        if body:
            parts.append("## 论文分析\n\n" + "\n\n".join(body))

    # 引用/被引双向链接
    citation_parts, _ = render_citations(entry["paper_dir"], index)
    parts.extend(citation_parts)

    # 附件区（外部相对链接，不复制文件）
    attach = ["## 附件"]
    pdf_path = entry["paper_dir"] / "paper.pdf"
    if pdf_path.exists():
        attach.append(f"- [paper.pdf]({compute_rel_path(entry['note_path'], pdf_path)})")
    else:
        attach.append("- paper.pdf（缺失）")
    md_path = entry["paper_dir"] / "paper.md"
    if md_path.exists():
        attach.append(f"- [全文 Markdown]({compute_rel_path(entry['note_path'], md_path)})")
    arxiv_url = meta.get("arxiv_url", "")
    if arxiv_url:
        attach.append(f"- [ArXiv 原文]({arxiv_url})")
    parts.append("\n".join(attach))

    return "\n\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="生成 Obsidian 论文笔记")
    parser.add_argument("--dry-run", action="store_true", help="只统计不写文件")
    args = parser.parse_args()

    if not PAPER_DIR.is_dir():
        print(f"✗ 论文目录不存在: {PAPER_DIR}")
        sys.exit(1)

    index = build_local_index()
    print(f"\n本地论文索引: {len(index)} 篇")

    stats = {
        "analysis": 0,
        "graph": 0,
        "dangling_refs": 0,
        "dangling_cits": 0,
        "written": 0,
    }

    for key in sorted(index.keys()):
        entry = index[key]
        note_dir = VAULT_DIR / entry["group"]
        note_path = note_dir / f"{entry['note_name']}.md"
        entry["note_path"] = note_path

        analysis = read_json(entry["paper_dir"], "analysis.json")
        if analysis:
            stats["analysis"] += 1

        _, dangling = render_citations(entry["paper_dir"], index)
        if dangling:
            stats["dangling_refs"] += dangling["references"]
            stats["dangling_cits"] += dangling["citations"]
            stats["graph"] += 1

        content = render_note(entry, index)

        if args.dry_run:
            print(f"  [dry-run] {note_path.relative_to(PROJECT_ROOT)}")
        else:
            note_dir.mkdir(parents=True, exist_ok=True)
            note_path.write_text(content, encoding="utf-8")
            stats["written"] += 1

    # 汇总
    print("\n" + "=" * 40)
    if not args.dry_run:
        print(f"生成笔记: {stats['written']} 篇")
    print(f"含 analysis.json: {stats['analysis']} 篇")
    print(f"含 citation_graph.json: {stats['graph']} 篇")
    print(f"库外引用(悬空链接): references {stats['dangling_refs']} 条 / citations {stats['dangling_cits']} 条")
    print("=" * 40)


if __name__ == "__main__":
    main()
