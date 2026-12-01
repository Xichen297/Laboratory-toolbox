# -*- coding: utf-8 -*-
"""
为每篇论文生成向量并存储：
1. 读取 paper/<topic>/<paper名>/analysis.json 与 final_label.json，拼接为文本
2. 使用 Qwen3-Embedding-0.6B 生成 1024 维向量（文档侧，不加 instruct 前缀）
3. 每篇论文目录下保存 paper_vectors.npy
4. 向量写入 db/papers.db 的 paper_vectors 表
5. 构建 FAISS 向量库 vector_db/（faiss.index + embeddings.npy + metadata.json）

用法：
    python get_embedding.py            # 全流程
    python get_embedding.py --only-faiss   # 跳过编码，用 DB 里已有的向量重建 vector_db/

预留：在 server_config.py 中配置 SERVER_HOST 后，编码自动走宿主机服务器
Embedding 服务（端口 8001），跳过本地模型加载。
"""
import argparse
import json
import os
import re
import sqlite3

import numpy as np
import torch
import torch.nn.functional as F

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PAPER_ROOT = os.path.join(BASE_DIR, "paper")
DB_PATH = os.path.join(BASE_DIR, "db", "papers.db")
VECTOR_DB_DIR = os.path.join(BASE_DIR, "vector_db")
MODEL_DIR = os.path.join(BASE_DIR, "Qwen3-Embedding-0.6B")

EMBED_DIM = 1024
MAX_LENGTH = 8192


def last_token_pool(last_hidden_states, attention_mask):
    left_padding = (attention_mask[:, -1].sum() == attention_mask.shape[0])
    if left_padding:
        return last_hidden_states[:, -1]
    else:
        sequence_lengths = attention_mask.sum(dim=1) - 1
        batch_size = last_hidden_states.shape[0]
        return last_hidden_states[
            torch.arange(batch_size, device=last_hidden_states.device), sequence_lengths
        ]


def scan_papers():
    """扫描论文目录，返回同时具备 analysis.json 和 final_label.json 的论文列表。"""
    papers = []
    skipped = []
    for topic in sorted(os.listdir(PAPER_ROOT)):
        topic_dir = os.path.join(PAPER_ROOT, topic)
        if not os.path.isdir(topic_dir):
            continue
        for name in os.listdir(topic_dir):
            paper_dir = os.path.join(topic_dir, name)
            if not os.path.isdir(paper_dir):
                continue
            analysis_path = os.path.join(paper_dir, "analysis.json")
            final_path = os.path.join(paper_dir, "final_label.json")
            if not (os.path.exists(analysis_path) and os.path.exists(final_path)):
                skipped.append((topic, name))
                continue

            with open(analysis_path, encoding="utf-8") as f:
                analysis = json.load(f)
            with open(final_path, encoding="utf-8") as f:
                final_label = json.load(f)

            title = ""
            try:
                title = analysis["基本信息"]["标题"]
            except (KeyError, TypeError):
                pass
            final_label_value = ""
            try:
                final_label_value = final_label["最终标签"]
            except (KeyError, TypeError):
                pass
            arxiv_id = parse_arxiv_id(os.path.join(paper_dir, "info.md"))
            rule_filter_path = os.path.join(paper_dir, "rule_filter.json")
            if not os.path.exists(rule_filter_path):
                rule_filter_path = ""

            papers.append({
                "paper_path": os.path.relpath(paper_dir, BASE_DIR).replace("\\", "/"),
                "topic": topic,
                "title": title,
                "arxiv_id": arxiv_id,
                "final_label": final_label_value,
                "analysis_path": os.path.relpath(analysis_path, BASE_DIR).replace("\\", "/"),
                "rule_filter_path": os.path.relpath(rule_filter_path, BASE_DIR).replace("\\", "/") if rule_filter_path else "",
                "paper_dir": paper_dir,
                "analysis": analysis,
                "final_label_json": final_label,
            })
    return papers, skipped


def parse_arxiv_id(info_md_path):
    """从 info.md 中正则提取 ArXiv ID。"""
    if not os.path.exists(info_md_path):
        return ""
    with open(info_md_path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"ArXiv\s*ID:\s*\**\s*([0-9]{4}\.[0-9]{4,5})", text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"arXiv\s*[:\s]*([0-9]{4}\.[0-9]{4,5})", text, re.IGNORECASE)
    return m.group(1) if m else ""


def build_texts(papers):
    """将 analysis.json + final_label.json 拼接为输入文本。"""
    texts = []
    for p in papers:
        text = (
            json.dumps(p["analysis"], ensure_ascii=False)
            + "\n"
            + json.dumps(p["final_label_json"], ensure_ascii=False)
        )
        texts.append(text)
    return texts


def encode_texts(model, tokenizer, texts, batch_size=4):
    """批量编码文本，返回 (N, EMBED_DIM) 归一化 float32 向量。"""
    all_embeddings = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            batch_dict = tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_LENGTH,
                return_tensors="pt",
            ).to(model.device)
            outputs = model(**batch_dict)
            embeddings = last_token_pool(outputs.last_hidden_state, batch_dict["attention_mask"])
            embeddings = F.normalize(embeddings, p=2, dim=1)
            all_embeddings.append(embeddings.cpu().numpy().astype(np.float32))
            print(f"  [编码] {min(i + batch_size, len(texts))}/{len(texts)}")
    return np.concatenate(all_embeddings, axis=0)


def save_per_paper_npy(papers, embeddings):
    """每篇论文目录下保存 paper_vectors.npy。"""
    for p, vec in zip(papers, embeddings):
        np.save(os.path.join(p["paper_dir"], "paper_vectors.npy"), vec)
    print(f"[完成] 已保存 {len(papers)} 个 paper_vectors.npy")


def upsert_to_db(papers, embeddings):
    """向量写入 db/papers.db 的 paper_vectors 表。"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS paper_vectors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_path TEXT UNIQUE NOT NULL,
            topic TEXT,
            title TEXT,
            arxiv_id TEXT,
            final_label TEXT,
            analysis_path TEXT,
            rule_filter_path TEXT,
            vector BLOB,
            dim INTEGER,
            created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    for p, vec in zip(papers, embeddings):
        conn.execute(
            """
            INSERT INTO paper_vectors
                (paper_path, topic, title, arxiv_id, final_label,
                 analysis_path, rule_filter_path, vector, dim)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(paper_path) DO UPDATE SET
                topic = excluded.topic,
                title = excluded.title,
                arxiv_id = excluded.arxiv_id,
                final_label = excluded.final_label,
                analysis_path = excluded.analysis_path,
                rule_filter_path = excluded.rule_filter_path,
                vector = excluded.vector,
                dim = excluded.dim,
                created_time = CURRENT_TIMESTAMP
            """,
            (p["paper_path"], p["topic"], p["title"], p["arxiv_id"],
             p["final_label"], p["analysis_path"], p["rule_filter_path"],
             vec.tobytes(), int(vec.shape[0])),
        )
    conn.commit()
    row_count = conn.execute("SELECT COUNT(*) FROM paper_vectors").fetchone()[0]
    conn.close()
    print(f"[完成] papers.db paper_vectors 表共 {row_count} 行")


def build_vector_db(papers, embeddings):
    """构建 vector_db/（faiss.index + embeddings.npy + metadata.json）。"""
    import faiss

    os.makedirs(VECTOR_DB_DIR, exist_ok=True)

    embeddings_path = os.path.join(VECTOR_DB_DIR, "embeddings.npy")
    np.save(embeddings_path, embeddings)

    index = faiss.IndexFlatIP(EMBED_DIM)
    index.add(embeddings.astype(np.float32))
    # Windows 下 faiss 的 C fopen 无法打开含中文的路径，改用 Python 写入
    with open(os.path.join(VECTOR_DB_DIR, "faiss.index"), "wb") as f:
        f.write(faiss.serialize_index(index))

    metadata = []
    for i, p in enumerate(papers):
        metadata.append({
            "id": i,
            "paper_path": p["paper_path"],
            "title": p["title"],
            "final_label": p["final_label"],
            "analysis_path": p["analysis_path"],
            "rule_filter_path": p["rule_filter_path"],
            "topic": p["topic"],
        })
    with open(os.path.join(VECTOR_DB_DIR, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(f"[完成] vector_db/ 已生成：faiss.index({index.ntotal} 条)、embeddings.npy、metadata.json")


def load_from_db():
    """从 DB 读取已有向量，用于 --only-faiss。"""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT paper_path, topic, title, final_label, analysis_path, "
        "rule_filter_path, vector, dim FROM paper_vectors ORDER BY id"
    ).fetchall()
    conn.close()
    papers = []
    embeddings = []
    for r in rows:
        paper_path, topic, title, final_label, analysis_path, rule_filter_path, vector, dim = r
        papers.append({
            "paper_path": paper_path,
            "topic": topic,
            "title": title,
            "final_label": final_label,
            "analysis_path": analysis_path,
            "rule_filter_path": rule_filter_path,
        })
        embeddings.append(np.frombuffer(vector, dtype=np.float32).reshape((int(dim),)))
    return papers, np.vstack(embeddings) if embeddings else np.empty((0, EMBED_DIM))


def encode_texts_via_server(texts, embed_url, batch_size=32):
    """
    通过宿主机服务器 Embedding 服务编码文本（预留接口，端口 8001）。

    接口约定：POST {"texts": [...]} → {"embeddings": [[...], ...]}
    文档侧不加 instruct 前缀（与本地编码路径保持一致）；
    返回向量统一做 L2 归一化，保证与 IndexFlatIP 索引的内积 == 余弦相似度。
    """
    import requests

    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        try:
            resp = requests.post(embed_url, json={"texts": batch}, timeout=300)
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Embedding 服务请求失败（{embed_url}）：{e}") from e
        if resp.status_code != 200:
            raise RuntimeError(
                f"Embedding 服务返回异常状态码 {resp.status_code}：{resp.text[:300]}"
            )
        try:
            embeddings = resp.json().get("embeddings")
        except ValueError as e:
            raise RuntimeError(f"Embedding 服务返回的不是合法 JSON：{resp.text[:300]}") from e
        if embeddings is None:
            raise RuntimeError("Embedding 服务响应中缺少 embeddings 字段")

        arr = np.asarray(embeddings, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[0] != len(batch):
            raise RuntimeError("Embedding 服务返回向量数量与输入文本数不一致")

        # L2 归一化，与本地编码路径保持一致
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        all_embeddings.append(arr / norms)
        print(f"  [编码] {min(i + batch_size, len(texts))}/{len(texts)}")
    return np.concatenate(all_embeddings, axis=0)


def func():
    parser = argparse.ArgumentParser(description="论文向量化：Qwen3-Embedding + DB + FAISS")
    parser.add_argument("--only-faiss", action="store_true",
                        help="跳过编码，用 DB 中已有向量重建 vector_db/")
    args = parser.parse_args()

    if args.only_faiss:
        papers, embeddings = load_from_db()
        print(f"从 DB 读取 {len(papers)} 篇论文向量")
        if len(papers) == 0:
            print("DB 中没有向量，请先运行 python get_embedding.py")
            return
        build_vector_db(papers, embeddings)
        return

    papers, skipped = scan_papers()
    print(f"[扫描] 待处理论文 {len(papers)} 篇，跳过（缺 final_label.json）{len(skipped)} 篇")
    for topic, name in skipped:
        print(f"  - 跳过: {topic}/{name}")
    if len(papers) == 0:
        print("没有可处理的论文，结束。")
        return

    # ===== 预留：宿主机服务器 Embedding 服务（改 server_config.py 的 SERVER_HOST 启用，端口 8001） =====
    try:
        import server_config
        _server_embed_url = server_config.SERVER_EMBED_URL
    except ImportError:
        _server_embed_url = ""

    texts = build_texts(papers)
    print(f"[编码] 共 {len(texts)} 条文本")

    if _server_embed_url:
        # 已配置服务器：走 HTTP Embedding 服务，跳过本地模型加载
        print(f"[编码] 使用宿主机服务器 Embedding 服务：{_server_embed_url}")
        embeddings = encode_texts_via_server(texts, _server_embed_url)
    else:
        from transformers import AutoModel, AutoTokenizer

        print("[模型] 加载 Qwen3-Embedding-0.6B ...")
        tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, padding_side="left")
        model = AutoModel.from_pretrained(MODEL_DIR, torch_dtype=torch.float32)
        model.eval()
        print("[模型] 加载完成")
        embeddings = encode_texts(model, tokenizer, texts)

    save_per_paper_npy(papers, embeddings)
    upsert_to_db(papers, embeddings)
    build_vector_db(papers, embeddings)

    print("\n===== 汇总 =====")
    print(f"处理论文数: {len(papers)}")
    print(f"跳过论文数: {len(skipped)}")
    print(f"向量维度: {embeddings.shape[1]}")
    print(f"DB 表 paper_vectors 行数: {len(papers)}")
    print(f"vector_db 目录: {VECTOR_DB_DIR}")


if __name__ == "__main__":
    func()
