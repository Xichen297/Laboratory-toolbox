"""测试去重：URL 规范化、内容 hash、模糊相似度。"""
from __future__ import annotations

from dedup.hash_dedup import content_hash, event_dedup_key, job_dedup_key, normalize_content
from dedup.similarity import is_duplicate, title_similarity
from dedup.url_dedup import canonical_url, urls_equivalent


class TestUrlDedup:
    def test_tracking_params_removed(self):
        a = "https://example.com/job/123?utm_source=wechat&id=1"
        b = "https://example.com/job/123?id=1"
        assert urls_equivalent(a, b)

    def test_fragment_removed(self):
        assert canonical_url("https://a.com/p#section") == canonical_url("https://a.com/p")

    def test_param_order(self):
        assert canonical_url("https://a.com/p?a=1&b=2") == canonical_url("https://a.com/p?b=2&a=1")

    def test_default_port(self):
        assert canonical_url("https://a.com:443/p") == canonical_url("https://a.com/p")


class TestHashDedup:
    def test_content_normalize(self):
        assert normalize_content("Hello,  World!") == "helloworld"

    def test_stable_hash(self):
        assert content_hash("华为 校招") == content_hash("华为校招")

    def test_job_key_ignores_layout(self):
        k1 = job_dedup_key("华为校招", "华为", "深圳 硕士")
        k2 = job_dedup_key("华为校招", "华为", "深圳硕士")
        assert k1 == k2


class TestSimilarity:
    def test_same_title(self):
        assert title_similarity("华为2027校园招聘", "华为2027校园招聘") > 95

    def test_duplicate_detection(self):
        assert is_duplicate(
            title_a="华为2027届校园招聘",
            title_b="华为2027校园招聘",
            company_a="华为",
            company_b="华为",
        )

    def test_not_duplicate(self):
        assert not is_duplicate(
            title_a="华为校招",
            title_b="腾讯校招",
            company_a="华为",
            company_b="腾讯",
        )
