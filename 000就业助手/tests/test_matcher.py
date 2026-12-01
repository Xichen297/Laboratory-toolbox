"""测试匹配评分。"""
from __future__ import annotations

from backend.services.matcher_service import match_job

_PROFILE = {
    "degree": ["硕士", "本科"],
    "majors": ["通信", "计算机", "人工智能"],
    "target_companies": ["华为", "海力士", "小米", "中兴"],
    "target_positions": ["AI Infra", "算子开发", "大模型", "AI算法", "通信算法"],
    "locations": ["深圳", "上海", "北京", "苏州", "济南"],
}


def _job(**overrides) -> dict:
    base = {
        "company": "",
        "position": [],
        "category": [],
        "majors": [],
        "degree": [],
        "locations": [],
        "description": "",
    }
    base.update(overrides)
    return base


class TestMatch:
    def test_full_match(self):
        job = _job(
            company="华为",
            position=["AI Infra 工程师"],
            category=["AI Infra"],
            majors=["计算机"],
            degree=["硕士"],
            locations=["深圳"],
        )
        score, reasons = match_job(job, _PROFILE)
        assert score == 100
        assert set(reasons) == {"目标企业", "岗位方向高度匹配", "专业匹配", "学历符合", "地点匹配"}

    def test_no_match(self):
        job = _job(company="某公司", position=["销售"], category=["其他"], majors=["文学"], degree=["博士"], locations=["拉萨"])
        score, reasons = match_job(job, _PROFILE)
        assert score == 0
        assert reasons == []

    def test_target_company_only(self):
        job = _job(company="华为")
        score, reasons = match_job(job, _PROFILE)
        assert score == 30
        assert reasons == ["目标企业"]

    def test_description_keyword_match(self):
        # 岗位字段为空，但描述中含关键词，应通过描述匹配
        job = _job(description="要求硕士学历，计算机专业，工作地点深圳")
        score, _ = match_job(job, _PROFILE)
        assert score == 40  # 专业 +20 学历 +10 地点 +10
