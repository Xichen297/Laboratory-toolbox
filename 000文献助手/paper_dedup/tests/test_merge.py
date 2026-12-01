# =========================
# 合并 / 拆分 / Canonical 元数据测试
# =========================

import unittest

from ..models import PaperRecord
from ..repository import Repository
from ._utils import TempDB, make_record, make_resolver


def _new_paper(resolver, **kwargs):
    """直接通过 resolver 新建一个实体，返回 (record, paper_id)"""
    record = make_record(**kwargs)
    result = resolver.resolve(record)
    return record, result.paper_id


class TestMerge(unittest.TestCase):
    def test_merge_papers(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)
        merger = resolver.merger

        # 标题不同确保创建两个独立实体（避免 resolve 时自动归并）
        _, paper_a = _new_paper(
            resolver,
            source="arxiv", source_id="2601.10001v1", arxiv_id="2601.10001v1",
            title="Paper Alpha",
            authors=["Yong Zhang"],
        )
        _, paper_b = _new_paper(
            resolver,
            source="rss", source_id="rss-alpha-1",
            title="Paper Beta",
            authors=["Yong Zhang"],
        )
        self.assertNotEqual(paper_a, paper_b)

        merger.merge_papers(paper_a, paper_b, reason="误合并修正", confidence=0.98)

        # records 全部迁移到 paper_a
        records_a = resolver.repo.get_paper_records(paper_a)
        self.assertEqual(len(records_a), 2)
        records_b = resolver.repo.get_paper_records(paper_b)
        self.assertEqual(len(records_b), 0)

        # merge_history 有记录
        history = resolver.repo.get_merge_history(paper_id=paper_a)
        self.assertTrue(any(h["source_paper_id"] == paper_b for h in history))

    def test_merge_history_written(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)
        merger = resolver.merger

        _, paper_a = _new_paper(
            resolver, source="rss", source_id="x-1", title="X",
        )
        _, paper_b = _new_paper(
            resolver, source="rss", source_id="y-1", title="Y",
        )
        merger.merge_papers(paper_a, paper_b, reason="test", confidence=0.9)
        history = resolver.repo.get_merge_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["source_paper_id"], paper_b)
        self.assertEqual(history[0]["target_paper_id"], paper_a)
        self.assertEqual(history[0]["confidence"], 0.9)


class TestSplit(unittest.TestCase):
    def test_split_record_undo_merge(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)
        merger = resolver.merger

        # paper A 两条记录（a-2 直接入库挂到 paper_a，不走 resolve 避免新建实体），
        # paper B 一条记录
        _, paper_a = _new_paper(
            resolver, source="rss", source_id="a-1", title="Alpha",
        )
        resolver.repo.insert_record(
            make_record(source="rss", source_id="a-2", title="Alpha Variant"),
            paper_a,
        )
        record_b, paper_b = _new_paper(
            resolver, source="rss", source_id="b-1", title="Beta",
        )
        record_b_id = resolver.repo.get_paper_records(paper_b)[0]["record_id"]

        # 误合并 B 到 A
        merger.merge_papers(paper_a, paper_b, reason="错误合并", confidence=0.95)
        self.assertEqual(len(resolver.repo.get_paper_records(paper_a)), 3)

        # 拆分：B 的记录回 B
        restored = merger.split_record(record_b_id)
        self.assertEqual(restored, paper_b)
        records_b = resolver.repo.get_paper_records(paper_b)
        self.assertEqual(len(records_b), 1)
        self.assertEqual(records_b[0]["record_id"], record_b_id)
        # A 还剩两条
        self.assertEqual(len(resolver.repo.get_paper_records(paper_a)), 2)

    def test_split_single_record_merge(self):
        """单记录合并后拆分 -> 回到原实体"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)
        merger = resolver.merger

        _, paper_a = _new_paper(
            resolver, source="rss", source_id="a-1", title="Alpha",
        )
        record_b, paper_b = _new_paper(
            resolver, source="rss", source_id="b-1", title="Beta",
        )
        record_b_id = resolver.repo.get_paper_records(paper_b)[0]["record_id"]

        merger.merge_papers(paper_a, paper_b)
        # 合并后 B 实体变空
        self.assertTrue(resolver.repo.delete_paper_if_empty(paper_b))

        restored = merger.split_record(record_b_id)
        self.assertEqual(restored, paper_b)
        # 实体被重建，记录归属正确
        records_b = resolver.repo.get_paper_records(paper_b)
        self.assertEqual(len(records_b), 1)
        self.assertEqual(records_b[0]["record_id"], record_b_id)


class TestCanonical(unittest.TestCase):
    def test_published_version_wins_title(self):
        """正式发表版优先：title/authors/venue 取会议版，abstract 取最新"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        # arXiv 版先入库（标题 A）
        r1 = make_record(
            source="arxiv", source_id="2602.10001v1", arxiv_id="2602.10001v1",
            title="Fast Serving of LLMs",
            authors=["Yong Zhang", "Wei Li"],
            abstract="shared abstract of the paper",
            published_at="2026-01-01",
        )
        resolver.resolve(r1)

        # 会议版后入库（标题相同 + 相同 abstract，保证加权分 >= 0.90 自动归并，
        # 便于验证 canonical 选择规则；venue/年份变化不影响归并）
        r2 = make_record(
            source="neurips", source_id="neurips-2026-001",
            title="Fast Serving of LLMs",
            authors=["Yong Zhang", "Wei Li"],
            abstract="shared abstract of the paper",
            published_at="2026-11-01",
            venue="NeurIPS 2026",
        )
        result = resolver.resolve(r2)
        self.assertTrue(result.matched, "会议版应归并到 arXiv 实体")

        # 合并后 canonical 应取正式发表版本（会议版记录更新）
        paper_id = resolver.repo.find_by_identifier("arxiv", "2602.10001")
        paper = resolver.repo.get_paper(paper_id)
        self.assertEqual(paper["canonical_venue"], "NeurIPS 2026")
        self.assertEqual(paper["canonical_title"], "Fast Serving of LLMs")


if __name__ == "__main__":
    unittest.main()
