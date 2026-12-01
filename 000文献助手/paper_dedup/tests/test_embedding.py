# =========================
# Embedding 语义匹配测试
# 覆盖规格十八: Case 6（标题相似但研究内容不同 -> 不合并）
# =========================

import unittest

from ._utils import FakeEmbeddingProvider, TempDB, make_record, make_resolver


class TestFakeEmbeddingProvider(unittest.TestCase):
    def setUp(self):
        self.provider = FakeEmbeddingProvider()

    def test_similar_texts(self):
        s = self.provider.similarity(
            "We propose a new architecture for KV cache compression",
            "We propose a novel architecture for KV cache compression",
        )
        self.assertGreater(s, 0.8)

    def test_different_texts(self):
        s = self.provider.similarity(
            "KV cache compression for LLM inference",
            "Quantum error correction for topological codes",
        )
        self.assertLess(s, 0.3)

    def test_empty(self):
        self.assertIsNone(self.provider.similarity("", "some text"))
        self.assertIsNone(self.provider.similarity(None, "some text"))


class TestTitleSimilarContentDifferent(unittest.TestCase):
    """Case 6: 标题相似但研究内容不同 -> same = False"""

    def test_not_merged(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv", source_id="2410.10001v1", arxiv_id="2410.10001v1",
            title="KV Cache Compression for Long Context LLMs",
            authors=["Yong Zhang", "Wei Li"],
            abstract="We propose token pruning strategies to compress the key-value "
                     "cache for efficient long context transformer inference.",
            published_at="2025-05-01",
        )
        result1 = resolver.resolve(r1)
        paper_id = result1.paper_id

        r2 = make_record(
            source="arxiv", source_id="2410.10002v1", arxiv_id="2410.10002v1",
            title="KV Cache Compression for Long Context LLMs",
            authors=["Yong Zhang", "Wei Li"],
            abstract="We study crop yield prediction using satellite images and "
                     "weather data in agricultural machine learning systems.",
            published_at="2025-06-01",
        )
        result2 = resolver.resolve(r2)
        self.assertFalse(result2.matched)
        self.assertNotEqual(result2.paper_id, paper_id)


if __name__ == "__main__":
    unittest.main()
