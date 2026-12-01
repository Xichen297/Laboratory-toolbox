"""测试解析层：RawJob -> 归一化字典。"""
from __future__ import annotations

from parser.normalizer import normalize_job
from parser.schemas import RawJob


class TestNormalizeJob:
    def test_basic(self):
        raw = RawJob(
            title="华为2027届校园招聘",
            company="华为技术有限公司",
            position="AI Infra 工程师",
            type="校招",
            locations=["深圳", "上海"],
            degree="硕士",
            majors="计算机",
            deadline="2027-09-30",
            source_id="demo",
            original_url="https://example.com/job/1",
        )
        norm = normalize_job(raw)
        assert norm["company"] == "华为"
        assert norm["type"] == "校招"
        assert "深圳" in norm["locations"]
        assert "硕士" in norm["degree"]
        assert norm["deadline"].month == 9

    def test_type_inferred(self):
        raw = RawJob(title="某公司算法实习生", raw_text="算法实习生招聘")
        norm = normalize_job(raw)
        assert norm["type"] == "实习"

    def test_category_classified(self):
        raw = RawJob(title="大模型算法工程师", raw_text="大模型算法")
        norm = normalize_job(raw)
        assert "大模型" in norm["category"]

    def test_company_from_title(self):
        raw = RawJob(title="小米AI算法工程师招聘", raw_text="小米")
        norm = normalize_job(raw)
        assert norm["company"] == "小米"
