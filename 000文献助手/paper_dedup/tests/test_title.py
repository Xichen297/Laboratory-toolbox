# =========================
# 标题归一化 / 相似度测试
# =========================

import unittest

from ..normalizer import normalize_title
from ..title_matcher import TitleMatcher


class TestNormalizeTitle(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(
            normalize_title("Efficient LLM Inference: A Survey"),
            "efficient llm inference a survey",
        )

    def test_html_removed(self):
        self.assertEqual(
            normalize_title("Efficient <b>LLM</b> Inference"),
            "efficient llm inference",
        )

    def test_url_removed(self):
        self.assertEqual(
            normalize_title("Efficient LLM Inference https://arxiv.org/abs/2405.12345"),
            "efficient llm inference",
        )

    def test_unicode_and_case(self):
        self.assertEqual(
            normalize_title("Attention Is ALL You Need"),
            "attention is all you need",
        )

    def test_leading_stopword_removed(self):
        self.assertEqual(
            normalize_title("A Survey on Cell-Free Massive MIMO"),
            "survey on cell free massive mimo",
        )

    def test_subtitle_not_cut(self):
        """不粗暴删除冒号后内容"""
        norm = normalize_title("Efficient LLM Inference: A Survey")
        self.assertIn("survey", norm)

    def test_empty(self):
        self.assertEqual(normalize_title(""), "")
        self.assertEqual(normalize_title(None), "")


class TestTitleSimilarity(unittest.TestCase):
    def setUp(self):
        self.matcher = TitleMatcher()

    def test_exact(self):
        self.assertEqual(
            self.matcher.similarity(
                "Attention Is All You Need", "Attention Is All You Need"
            ),
            1.0,
        )

    def test_punctuation_variants(self):
        self.assertEqual(
            self.matcher.similarity(
                "Attention Is All You Need",
                "Attention Is All You Need!",
            ),
            1.0,
        )

    def test_similar_not_same(self):
        s = self.matcher.similarity(
            "Efficient LLM Serving with Disaggregated Prefill and Decode",
            "Efficient LLM Serving with Disaggregated Prefill and Decode for Long Contexts",
        )
        self.assertGreater(s, 0.7)
        self.assertLess(s, 1.0)

    def test_different(self):
        s = self.matcher.similarity(
            "Attention Is All You Need",
            "A Survey on Graph Neural Networks",
        )
        self.assertLess(s, 0.3)

    def test_empty_returns_none(self):
        self.assertIsNone(self.matcher.similarity("", "Attention Is All You Need"))

    def test_shared_keywords_still_distinguishable(self):
        """Case 7 前置：共享大量关键词的两篇论文，标题相似但不完全相同"""
        s = self.matcher.similarity(
            "Efficient LLM Inference on Edge Devices",
            "Efficient LLM Inference in Cloud Data Centers",
        )
        # 共享 "efficient llm inference" 三词（共 6/7 词），Jaccard=0.30 ->
        # 相似度明显高于完全无关（<0.3），但远不到 1.0
        self.assertGreater(s, 0.30)
        # 且低于候选阈值 0.50，保证 Case 7 不产生候选
        self.assertLess(s, 0.50)


if __name__ == "__main__":
    unittest.main()
