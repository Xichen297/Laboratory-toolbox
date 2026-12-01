# =========================
# 标识符规范化 / 精确匹配测试
# 覆盖规格十八: Case 2（arXiv URL 不同写法）、Case 3（v1/v2）
# =========================

import unittest

from ..identifier import extract_identifiers, normalize_doi, parse_arxiv
from ._utils import TempDB, make_record, make_resolver


class TestNormalizeDOI(unittest.TestCase):
    def test_url_prefix(self):
        self.assertEqual(
            normalize_doi("https://doi.org/10.1234/ABC"), "10.1234/abc"
        )

    def test_doi_prefix(self):
        self.assertEqual(normalize_doi("doi:10.1234/ABC"), "10.1234/abc")

    def test_bare(self):
        self.assertEqual(normalize_doi("10.1234/abc"), "10.1234/abc")

    def test_upper_and_trailing(self):
        self.assertEqual(normalize_doi("10.1000/XYZ.123"), "10.1000/xyz.123")

    def test_invalid(self):
        self.assertEqual(normalize_doi("not a doi"), "")


class TestParseArxiv(unittest.TestCase):
    def test_bare_id(self):
        self.assertEqual(parse_arxiv("2405.12345"), ("2405.12345", ""))

    def test_arxiv_prefix(self):
        self.assertEqual(parse_arxiv("arXiv:2405.12345"), ("2405.12345", ""))

    def test_with_version(self):
        self.assertEqual(parse_arxiv("2405.12345v2"), ("2405.12345", "2"))

    def test_abs_url(self):
        self.assertEqual(
            parse_arxiv("https://arxiv.org/abs/2405.12345v1"),
            ("2405.12345", "1"),
        )

    def test_pdf_url(self):
        self.assertEqual(
            parse_arxiv("https://arxiv.org/pdf/2405.12345v3"),
            ("2405.12345", "3"),
        )


class TestExtractIdentifiers(unittest.TestCase):
    def test_multi_identifiers(self):
        record = make_record(
            source="openreview",
            source_id="abc123",
            url="https://openreview.net/forum?id=abc123",
            doi="10.1234/xyz",
            arxiv_id="2405.12345v2",
        )
        idents = extract_identifiers(record)
        types = {i.identifier_type: i.identifier for i in idents}
        self.assertEqual(types["arxiv"], "2405.12345")
        self.assertEqual(types["doi"], "10.1234/xyz")
        self.assertEqual(types["openreview"], "abc123")


class TestIdentifierMatchResolver(unittest.TestCase):
    """Case 2: arXiv URL 不同写法 -> 同一 paper_id"""

    def test_arxiv_url_variants(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv",
            source_id="2405.12345v1",
            arxiv_id="2405.12345v1",
            url="https://arxiv.org/abs/2405.12345",
            title="Attention Is All You Need",
        )
        result1 = resolver.resolve(r1)
        self.assertFalse(result1.matched)
        paper_id = result1.paper_id

        r2 = make_record(
            source="arxiv",
            source_id="2405.12345",
            arxiv_id="arXiv:2405.12345",
            url="arXiv:2405.12345",
            title="Attention Is All You Need",
        )
        result2 = resolver.resolve(r2)
        self.assertTrue(result2.matched)
        self.assertEqual(result2.paper_id, paper_id)
        self.assertEqual(result2.method, "identifier_exact")
        self.assertEqual(result2.confidence, 1.0)

    def test_arxiv_v1_v2_same_paper_different_version(self):
        """Case 3: v1/v2 -> 同一 paper_id，version 分别保留"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv", source_id="2405.12345v1", arxiv_id="2405.12345v1",
            title="Attention Is All You Need", version="1",
        )
        result1 = resolver.resolve(r1)
        paper_id = result1.paper_id
        self.assertEqual(result1.version, "1")

        r2 = make_record(
            source="arxiv", source_id="2405.12345v2", arxiv_id="2405.12345v2",
            title="Attention Is All You Need", version="2",
        )
        result2 = resolver.resolve(r2)
        self.assertTrue(result2.matched)
        self.assertEqual(result2.paper_id, paper_id)
        self.assertEqual(result2.version, "2")

        # 两个 version 记录都保留
        records = resolver.repo.get_paper_records(paper_id)
        versions = sorted(r["version"] for r in records)
        self.assertEqual(versions, ["1", "2"])
        # 只创建了一个实体
        entities = resolver.repo.find_by_identifier("arxiv", "2405.12345")
        self.assertEqual(entities, paper_id)


if __name__ == "__main__":
    unittest.main()
