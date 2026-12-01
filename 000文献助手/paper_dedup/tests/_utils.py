# =========================
# 测试公共工具
# =========================
# FakeEmbeddingProvider: 按 token hash 构造可控向量（相似文本高相似、
#   不同文本低相似），不加载真实模型，保证测试完全离线。
# make_resolver: 每个测试用独立临时数据库 + fake provider。
# =========================

from __future__ import annotations

import os
import tempfile

from ..embedding_matcher import EmbeddingProvider
from ..models import PaperRecord
from ..resolver import Resolver, load_config

try:
    import numpy as np
except ImportError:
    np = None


class FakeEmbeddingProvider(EmbeddingProvider):
    """
    按 token 集合 hash 生成 L2 归一化向量（dim=1024）。
    共享 token 越多相似度越高；完全不共享 -> 接近正交。
    """

    def __init__(self, dim=1024):
        self.dim = dim

    def embed_text(self, texts):
        if np is None:
            return None
        vecs = []
        for text in texts:
            v = np.zeros(self.dim)
            for tok in set(str(text).split()):
                v[abs(hash(tok)) % self.dim] += 1.0
            norm = float(np.linalg.norm(v))
            if norm > 0.0:
                v = v / norm
            vecs.append(v)
        return np.array(vecs, dtype=np.float32)


class TempDB:
    """测试用临时数据库目录上下文"""

    def __init__(self):
        self._tmpdir = tempfile.TemporaryDirectory()

    @property
    def db_path(self):
        return os.path.join(self._tmpdir.name, "test.db")

    def cleanup(self):
        self._tmpdir.cleanup()


def make_resolver(tmp_db, embedding=None, llm=None):
    """
    构造测试 Resolver：独立临时库 + 可选 fake 注入。

    embedding: None（用 FakeEmbeddingProvider）或自定义 provider
    llm:       None（不启用）或 FakeLLMVerifier 实例
    """
    config = load_config()
    config["database"]["path"] = tmp_db.db_path
    provider = embedding if embedding is not None else FakeEmbeddingProvider()
    return Resolver(config=config, embedding_provider=provider, llm_verifier=llm)


def make_record(**kwargs):
    """便捷构造 PaperRecord，默认填充必填字段"""
    defaults = {
        "source": "rss",
        "source_id": "",
        "title": "",
        "authors": [],
        "abstract": "",
    }
    defaults.update(kwargs)
    return PaperRecord(**defaults)
