# =========================
# 去重主流程测试
# 覆盖规格十八: Case 1（完全相同）、Case 4（arXiv -> 会议）、
#              Case 7（共享关键词不误合并）、Case 8（完全不同）
# =========================

import unittest

from ..llm_verifier import FakeLLMVerifier
from ._utils import TempDB, make_record, make_resolver


class TestCase1Identical(unittest.TestCase):
    """Case 1: 完全相同 -> same = True"""

    def test_identical_record_twice(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        record = make_record(
            source="rss", source_id="item-0001",
            title="Efficient LLM Inference: A Survey",
            authors=["Yong Zhang"],
            abstract="A comprehensive survey of LLM inference techniques.",
            url="https://example.com/paper/1",
        )
        result1 = resolver.resolve(record)
        self.assertFalse(result1.matched)
        paper_id = result1.paper_id

        result2 = resolver.resolve(record)
        self.assertTrue(result2.matched)
        self.assertEqual(result2.paper_id, paper_id)
        self.assertEqual(result2.method, "identifier_exact")
        self.assertEqual(result2.confidence, 1.0)


class TestCase4ArxivToConference(unittest.TestCase):
    """Case 4: arXiv 预印本 -> 会议正式版 -> 归并为同一实体"""

    def test_weighted_score_merge(self):
        """标题一致 + 作者一致 + abstract 高相似 -> 加权分直接 >= 0.90"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        arxiv_rec = make_record(
            source="arxiv", source_id="2405.12345v1", arxiv_id="2405.12345v1",
            title="Efficient LLM Serving with Disaggregated Prefill and Decode",
            authors=["Yong Zhang", "Wei Li", "Fang Chen"],
            abstract="We propose disaggregating prefill and decode phases to improve "
                     "throughput of large language model serving systems with KV cache.",
            published_at="2025-06-01",
            venue="",
            version="1",
        )
        r1 = resolver.resolve(arxiv_rec)
        self.assertFalse(r1.matched)
        paper_id = r1.paper_id

        # 会议版：标题相同（常见），abstract 改写（共享 ~17/19 token，cos≈0.85），
        # venue/年份变化 -> title 1.0 + author 1.0 + abstract 0.85 + year 1.0
        # = 加权分 ≈0.955 >= 0.90，直接 weighted_score 归并
        conf_rec = make_record(
            source="neurips", source_id="neurips-2026-1234",
            title="Efficient LLM Serving with Disaggregated Prefill and Decode",
            authors=["Yong Zhang", "Wei Li", "Fang Chen"],
            abstract="This paper proposes disaggregating prefill and decode phases "
                     "to improve throughput of large language model serving systems "
                     "with KV cache.",
            published_at="2026-09-01",
            venue="NeurIPS 2026",
        )
        r2 = resolver.resolve(conf_rec)
        self.assertTrue(r2.matched, f"应归并到同一实体: {r2}")
        self.assertEqual(r2.paper_id, paper_id)
        self.assertIn(r2.method, ("weighted_score", "llm_verified"))
        self.assertGreaterEqual(r2.confidence, 0.90)

        # 两条记录都保留在同一实体下
        records = resolver.repo.get_paper_records(paper_id)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["source"], "arxiv")
        self.assertEqual(records[1]["source"], "neurips")

    def test_llm_verify_merge(self):
        """标题/作者/年份相同、abstract 改写较大 -> 加权分落 0.75~0.90
        -> 由 LLM 判定归并（arXiv -> 会议版）"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp, llm=FakeLLMVerifier(same_paper=True, confidence=0.93))

        arxiv_rec = make_record(
            source="arxiv", source_id="2501.10001v1", arxiv_id="2501.10001v1",
            title="Memory-Efficient Transformer Inference via Layer-wise Quantization",
            authors=["Yong Zhang"],
            abstract="we propose a method for efficient transformer inference using quantization",
            published_at="2025-01-15",
        )
        r1 = resolver.resolve(arxiv_rec)
        paper_id = r1.paper_id

        # 会议版：标题一致但 abstract 大幅改写（token 重叠 ~4/10）
        # title=1.0 author=1.0 abstract≈0.37 year=1.0 -> 加权分≈0.81（LLM 区间）
        conf_rec = make_record(
            source="icml", source_id="icml-2026-077",
            title="Memory-Efficient Transformer Inference via Layer-wise Quantization",
            authors=["Yong Zhang"],
            abstract="we study a technique for fast transformer serving with batching and caching",
            published_at="2026-07-01",
            venue="ICML 2026",
        )
        r2 = resolver.resolve(conf_rec)
        self.assertTrue(r2.matched, f"LLM 应判定为同一论文: {r2}")
        self.assertEqual(r2.paper_id, paper_id)
        self.assertEqual(r2.method, "llm_verified")
        self.assertGreaterEqual(r2.confidence, 0.90)

    def test_llm_rejects_when_not_same(self):
        """加权分落 LLM 区间（≈0.86）但 LLM 判定不同论文 -> 不合并，创建新实体"""
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp, llm=FakeLLMVerifier(same_paper=False))

        r1 = make_record(
            source="arxiv", source_id="2501.20001v1", arxiv_id="2501.20001v1",
            title="Deep Reinforcement Learning for Robot Navigation",
            authors=["Yong Zhang"],
            abstract="we train navigation policies for mobile robots using reinforcement learning",
            published_at="2025-02-01",
        )
        r1_result = resolver.resolve(r1)
        paper_id = r1_result.paper_id

        r2 = make_record(
            source="icra", source_id="icra-2026-010",
            title="Deep Reinforcement Learning for Robot Navigation",
            authors=["Yong Zhang"],
            abstract="we learn control policies for autonomous wheeled robots with deep reinforcement learning",
            published_at="2026-05-01",
            venue="ICRA 2026",
        )
        result = resolver.resolve(r2)
        self.assertFalse(result.matched)
        self.assertEqual(result.method, "new_entity")
        self.assertNotEqual(result.paper_id, paper_id)


class TestCase7SharedKeywords(unittest.TestCase):
    """Case 7: 不同论文但共享大量关键词 -> 不能误合并"""

    def test_not_merged(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv", source_id="2502.10001v1", arxiv_id="2502.10001v1",
            title="Efficient LLM Inference on Edge Devices",
            authors=["Yong Zhang", "Wei Li"],
            abstract="We optimize large language model inference for resource "
                     "constrained edge devices with pruning and sparsity.",
            published_at="2025-03-01",
        )
        resolver.resolve(r1)

        r2 = make_record(
            source="arxiv", source_id="2502.10002v1", arxiv_id="2502.10002v1",
            title="Efficient LLM Inference in Cloud Data Centers",
            authors=["Alice Johnson", "Bob Smith"],
            abstract="We schedule large language model inference across cloud GPU "
                     "clusters with dynamic batching and load balancing.",
            published_at="2025-04-01",
        )
        result = resolver.resolve(r2)
        self.assertFalse(result.matched)


class TestCase8TotallyDifferent(unittest.TestCase):
    """Case 8: 完全不同论文 -> same = False"""

    def test_not_merged(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        r1 = make_record(
            source="arxiv", source_id="2503.10001v1", arxiv_id="2503.10001v1",
            title="Quantum Error Correction with Surface Codes",
            authors=["Yong Zhang"],
            abstract="We analyze threshold behavior of surface code quantum error "
                     "correcting codes under biased noise models.",
            published_at="2025-05-01",
        )
        r1_result = resolver.resolve(r1)

        r2 = make_record(
            source="arxiv", source_id="2503.10002v1", arxiv_id="2503.10002v1",
            title="Graphene-based Biosensors for Glucose Detection",
            authors=["Alice Johnson"],
            abstract="We develop electrochemical glucose biosensors using graphene "
                     "electrodes modified with glucose oxidase enzymes.",
            published_at="2025-06-01",
        )
        result2 = resolver.resolve(r2)
        self.assertFalse(result2.matched)
        self.assertNotEqual(result2.paper_id, r1_result.paper_id)


class TestBatchResolve(unittest.TestCase):
    def test_resolve_batch(self):
        tmp = TempDB()
        self.addCleanup(tmp.cleanup)
        resolver = make_resolver(tmp)

        records = [
            make_record(source="rss", source_id="a-1", title="Paper Alpha"),
            make_record(source="rss", source_id="b-1", title="Paper Beta"),
        ]
        results = resolver.resolve_batch(records)
        self.assertEqual(len(results), 2)
        self.assertFalse(results[0].matched)
        self.assertFalse(results[1].matched)
        self.assertNotEqual(results[0].paper_id, results[1].paper_id)


if __name__ == "__main__":
    unittest.main()
