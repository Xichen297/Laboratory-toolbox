# =========================
# Abstract Embedding 语义匹配
# =========================
# EmbeddingProvider 抽象接口（不写死具体模型，通过 config 指定 provider）。
# 默认实现复用 rag/embedding.py 的 EmbeddingClient（本地 Qwen3-Embedding-0.6B，
# 纯本地离线可用）。构造 EmbeddingClient 时会做网络探测，因此采用懒加载：
# 首次真正 embed 时才初始化，失败则永久降级返回 None（不影响 L1~L3 匹配）。
# =========================

from __future__ import annotations

import logging

logger = logging.getLogger("paper_dedup.embedding")


class EmbeddingProvider:
    """文本 Embedding 抽象接口"""

    def embed_text(self, texts):
        """
        输入文本列表，返回 (N, dim) 的 L2 归一化 float32 向量；
        失败/不可用时返回 None（调用方按字段缺失降权）。
        """
        raise NotImplementedError

    def similarity(self, text_a, text_b):
        """两条文本的余弦相似度；任一不可用返回 None"""
        if not text_a or not text_b:
            return None
        vectors = self.embed_text([text_a, text_b])
        if vectors is None or len(vectors) < 2:
            return None
        va, vb = vectors[0], vectors[1]
        norm_a = float((va @ va) ** 0.5)
        norm_b = float((vb @ vb) ** 0.5)
        if norm_a == 0.0 or norm_b == 0.0:
            return None
        return round(float(va @ vb / (norm_a * norm_b)), 4)


class LocalEmbeddingProvider(EmbeddingProvider):
    """
    复用 rag/embedding.py 的 EmbeddingClient（本地 Qwen3-Embedding-0.6B 或 API）。
    懒加载 + 失败永久降级。
    """

    def __init__(self, api_url=None, model_path=None, use_api=None, batch_size=4):
        self.api_url = api_url
        self.model_path = model_path
        self.use_api = use_api
        self.batch_size = batch_size
        self._client = None
        self._failed = False

    def _ensure_client(self):
        if self._client is not None or self._failed:
            return self._client
        try:
            from rag.embedding import EmbeddingClient

            self._client = EmbeddingClient(
                api_url=self.api_url,
                model_path=self.model_path,
                use_api=self.use_api,
            )
        except Exception as e:
            logger.warning("Embedding 初始化失败，降级为不使用语义匹配: %s", e)
            self._failed = True
            self._client = None
        return self._client

    def embed_text(self, texts):
        client = self._ensure_client()
        if client is None:
            return None
        try:
            return client.encode(list(texts), is_query=False)
        except Exception as e:
            logger.warning("Embedding 调用失败，本次降级: %s", e)
            return None


class NoopEmbeddingProvider(EmbeddingProvider):
    """禁用时的占位实现：什么都不做，返回 None"""

    def embed_text(self, texts):
        return None


def make_embedding_provider(config):
    """
    按配置创建 EmbeddingProvider。

    config["embedding"]:
        provider: "none" | "api" | "local"
        api_url / model_path / use_api / batch_size
    """
    cfg = config.get("embedding") or {}
    provider_name = (cfg.get("provider") or "none").lower()

    if provider_name == "none":
        return NoopEmbeddingProvider()

    return LocalEmbeddingProvider(
        api_url=cfg.get("api_url") or None,
        model_path=cfg.get("model_path") or None,
        use_api=cfg.get("use_api") if cfg.get("use_api") is not None else None,
        batch_size=cfg.get("batch_size", 4),
    )
