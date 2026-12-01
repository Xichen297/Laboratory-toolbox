# =========================
# 作者归一化 / 相似度测试
# 覆盖规格十八: Case 5（标题相同但作者不同 -> 不合并）
# =========================

import unittest

from ..author_matcher import author_pair_similarity, author_similarity
from ..normalizer import normalize_author
from ._utils import TempDB, make_record, make_resolver


class TestNormalizeAuthor(unittest.TestCase):
    def test_last_comma_first(self):
        self.assertEqual(normalize_author("Zhang, Yong"), "yong zhang")

    def test_extra_spaces(self):
        self.assertEqual(normalize_author("Yong  Zhang"), "yong zhang")

    def test_initial(self):
        self.assertEqual(normalize_author("Y. Zhang"), "y zhang")

    def test_case(self):
        self.assertEqual(normalize_author("YONG ZHANG"), "yong zhang")


class TestAuthorPair(unittest.TestCase):
    def test_full_vs_full(self):
        self.assertEqual(author_pair_similarity("Yong Zhang", "Yong Zhang"), 1.0)

    def test_full_vs_initial(self):
        self.assertGreaterEqual(author_pair_similarity("Y. Zhang", "Yong Zhang"), 0.5)

    def test_different_people(self):
        self.assertLess(author_pair_similarity("Yong Zhang", "Wei Wang"), 0.5)


class TestAuthorList(unittest.TestCase):
    def test_same_list(self):
        a = ["Yong Zhang", "Wei Li", "Fang Chen"]
        self.assertEqual(author_similarity(a, list(a)), 1.0)

    def test_same_people_varied_format(self):
        a = ["Y. Zhang", "Wei Li", "F. Chen"]
        b = ["Yong Zhang", "Li, Wei", "Fang Chen"]
        self.assertGreaterEqual(author_similarity(a, b), 0.8)

    def test_first_author_weight(self):
        """首作者权重 0.5：仅首作者换人、其余作者完全相同 -> 分数掉一半"""
        a = ["Yong Zhang", "Wei Li", "Fang Chen"]
        same_first = ["Yong Zhang", "Wei Li", "Fang Chen"]   # 完全一致 -> 1.0
        diff_first = ["Wei Li", "Wei Li", "Fang Chen"]       # 首作者换成 Li -> 0.5
        self.assertGreater(
            author_similarity(a, same_first),   # 1.0
            author_similarity(a, diff_first),   # 0.5 * 0 + 0.5 * 1.0
        )

    def test_empty_returns_none(self):
        self.assertIsNone(author_similarity([], ["Yong Zhang"]))
        self.assertIsNone(author_similarity(["Yong Zhang"], None))


class TestSameTitleDifferentAuthors(unittest.TestCase):
    """Case 5: 标题相同但作者不同 -> same = False"""

    def test_not_merged(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv", source_id="2405.11111v1", arxiv_id="2405.11111v1",
            title="Fast Matrix Multiplication",
            authors=["Yong Zhang", "Wei Li"],
            abstract="We propose a new algorithm for fast matrix multiplication "
                     "using tensor decomposition techniques.",
            published_at="2025-01-01",
        )
        result1 = resolver.resolve(r1)
        paper_id = result1.paper_id

        r2 = make_record(
            source="arxiv", source_id="2405.22222v1", arxiv_id="2405.22222v1",
            title="Fast Matrix Multiplication",
            authors=["Alice Johnson", "Bob Smith"],
            abstract="We study randomized algorithms for multiplying matrices "
                     "with low-rank structure in scientific computing.",
            published_at="2026-03-01",
        )
        result2 = resolver.resolve(r2)
        self.assertFalse(result2.matched)
        self.assertNotEqual(result2.paper_id, paper_id)


if __name__ == "__main__":
    unittest.main()
