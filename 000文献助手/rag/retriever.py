# -*- coding: utf-8 -*-
"""
FAISS 检索模块
==============
加载 vector_db/ 下的 FAISS 索引与 metadata.json，
将用户问题编码为向量后检索 Top-K 相关论文。

相似度说明：
    建库时文档向量已 L2 归一化，索引类型为 IndexFlatIP（内积），
    因此检索分数即余弦相似度；若索引为 L2 距离类型，则自动转换为相似度。
"""

import json
import os

import numpy as np


class PaperRetriever:
    """FAISS 论文检索器。"""

    # 索引文件候选名（兼容不同命名习惯：建库脚本使用 faiss.index）
    INDEX_CANDIDATES = ("faiss.index", "index.faiss")

    def __init__(
        self,
        index_path: str | None = None,
        metadata_path: str | None = None,
        embedding_client=None,
        base_dir: str | None = None,
    ):
        """
        参数：
            index_path:       FAISS 索引文件路径；默认 <项目根目录>/vector_db/faiss.index
            metadata_path:    元数据文件路径；默认 <项目根目录>/vector_db/metadata.json
            embedding_client: EmbeddingClient 实例；不传则自动创建默认实例
            base_dir:         项目根目录；默认由本文件位置推导（rag 包的上一级）
        """
        # 项目根目录 = rag 包的上一级目录（由 __file__ 推导，不写死绝对路径）
        self._base_dir = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        vector_db_dir = os.path.join(self._base_dir, "vector_db")

        self.index_path = index_path or self._resolve_index_path(vector_db_dir)
        self.metadata_path = metadata_path or os.path.join(vector_db_dir, "metadata.json")

        if embedding_client is None:
            from .embedding import EmbeddingClient  # 延迟导入，避免循环依赖

            embedding_client = EmbeddingClient()
        self.embedding_client = embedding_client

        # 加载索引与元数据（文件缺失时给出明确错误提示）
        self.index = self._load_index()
        self.metadata = self._load_metadata()

    # ------------------------------------------------------------------
    # 加载
    # ------------------------------------------------------------------
    @classmethod
    def _resolve_index_path(cls, vector_db_dir: str) -> str:
        """在 vector_db 目录中查找索引文件，找不到时给出明确提示。"""
        if not os.path.isdir(vector_db_dir):
            raise FileNotFoundError(
                f"向量库目录不存在：{vector_db_dir}。"
                f"请先运行 get_embedding.py 构建向量库"
                f"（生成 vector_db/faiss.index 与 vector_db/metadata.json）。"
            )
        for name in cls.INDEX_CANDIDATES:
            candidate = os.path.join(vector_db_dir, name)
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(
            f"向量库目录 {vector_db_dir} 中未找到索引文件"
            f"（已尝试：{', '.join(cls.INDEX_CANDIDATES)}）。"
            f"请先运行 get_embedding.py 构建向量库。"
        )

    def _load_index(self):
        """读取并反序列化 FAISS 索引。"""
        import faiss

        if not os.path.isfile(self.index_path):
            raise FileNotFoundError(f"FAISS 索引文件不存在：{self.index_path}")

        with open(self.index_path, "rb") as f:
            data = f.read()
        try:
            # 用 Python 读字节再反序列化：
            # Windows 下 faiss 的 C fopen 无法打开含中文的路径，字节方式可规避
            return faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))
        except Exception as e:
            raise RuntimeError(f"FAISS 索引加载失败（{self.index_path}）：{e}") from e

    def _load_metadata(self) -> list:
        """读取 metadata.json（向量 id → 论文信息 的列表）。"""
        if not os.path.isfile(self.metadata_path):
            raise FileNotFoundError(f"元数据文件不存在：{self.metadata_path}")

        with open(self.metadata_path, encoding="utf-8") as f:
            metadata = json.load(f)
        if not isinstance(metadata, list):
            raise ValueError(f"{self.metadata_path} 格式错误：顶层必须是列表")
        return metadata

    # ------------------------------------------------------------------
    # 检索
    # ------------------------------------------------------------------
    def search(self, query: str, top_k: int = 5) -> list:
        """
        检索与 query 最相关的 Top-K 篇论文。

        参数：
            query: 用户问题
            top_k: 返回论文数量
        返回：
            列表，每项为：
            {
                "score":      相似度（内积索引即余弦相似度，越大越相关）,
                "title":      论文标题,
                "paper_path": 论文目录相对路径,
                "metadata":   该论文在 metadata.json 中的完整元数据,
            }
        """
        if not query or not str(query).strip():
            raise ValueError("查询文本不能为空")

        # 1) 查询向量化（查询侧自动添加 instruct 前缀）
        vector = np.asarray(
            self.embedding_client.encode(query, is_query=True), dtype=np.float32
        ).reshape(1, -1)

        # 2) 维度校验：不一致说明 Embedding 模型与建库模型不同
        if vector.shape[1] != self.index.d:
            raise ValueError(
                f"查询向量维度（{vector.shape[1]}）与索引维度（{self.index.d}）不一致。"
                f"请确认使用与建库一致的 Qwen3-Embedding-0.6B 模型。"
            )

        # 3) FAISS 检索（索引内向量数不足 top_k 时自动收缩）
        n_total = self.index.ntotal
        if n_total == 0:
            print("[Retriever] 警告：FAISS 索引为空（0 条向量），请先运行 get_embedding.py 建库。")
            return []
        top_k = min(max(int(top_k), 1), n_total)
        scores, ids = self.index.search(vector, top_k)
        similarities = self._to_similarity(scores[0])

        # 4) 组装结果（id 越界或 metadata 缺失时跳过，保证健壮）
        results = []
        for similarity, pid in zip(similarities, ids[0]):
            pid = int(pid)
            if pid < 0 or pid >= len(self.metadata):
                continue
            meta = self.metadata[pid]
            results.append({
                "score": round(float(similarity), 4),
                "title": meta.get("title", ""),
                "paper_path": meta.get("paper_path", ""),
                "metadata": meta,
            })
        return results

    def _to_similarity(self, scores: np.ndarray) -> np.ndarray:
        """把索引返回的分数统一转换为相似度（越大越相关）。"""
        import faiss

        if self.index.metric_type == faiss.METRIC_L2:
            # L2 距离索引：距离越小越相关，转换为 (0, 1] 的相似度
            return 1.0 / (1.0 + scores)
        # 内积索引（METRIC_INNER_PRODUCT）：建库向量已归一化，内积即余弦相似度
        return scores

    def __len__(self) -> int:
        """索引中的向量总数。"""
        return self.index.ntotal
