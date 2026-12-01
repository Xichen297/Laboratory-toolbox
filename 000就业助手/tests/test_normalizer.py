"""测试归一化器：公司清洗、日期解析、类型/分类。"""
from __future__ import annotations

from datetime import datetime

from parser.normalizer import (
    classify_category,
    clean_company,
    normalize_degree,
    normalize_type,
    parse_date,
)


class TestCompany:
    def test_clean_known_alias(self):
        assert clean_company("华为技术有限公司") == "华为"
        assert clean_company("SK海力士半导体") == "海力士"

    def test_clean_suffix(self):
        assert clean_company("中兴通讯股份有限公司") == "中兴"
        assert clean_company("腾讯科技（深圳）有限公司") == "腾讯"

    def test_clean_recruit_suffix(self):
        assert clean_company("小米校园招聘") == "小米"


class TestType:
    def test_type_by_keyword(self):
        assert normalize_type("", "2027届校园招聘") == "校招"
        assert normalize_type("", "算法实习生") == "实习"
        assert normalize_type("", "社会招聘") == "社招"
        assert normalize_type("", "网申通道") == "网申"

    def test_type_keep_valid(self):
        assert normalize_type("社招", "") == "社招"

    def test_type_default(self):
        assert normalize_type("", "无关键信息") == "其他"


class TestCategory:
    def test_classify(self):
        assert "大模型" in classify_category("大模型算法工程师", [])
        assert "通信" in classify_category("5G通信算法", [])
        assert "芯片" in classify_category("芯片设计", [])

    def test_classify_default(self):
        assert classify_category("普通文职", []) == ["其他"]


class TestDegree:
    def test_degree(self):
        assert "硕士" in normalize_degree("要求硕士及以上学历", [])
        assert "本科" in normalize_degree("本科", [])


class TestDate:
    def test_absolute_date(self):
        d = parse_date("2027-09-15")
        assert d == datetime(2027, 9, 15)

    def test_relative_date(self):
        base = datetime(2026, 9, 2, 10, 0, 0)
        d = parse_date("3天前", base=base)
        assert d == datetime(2026, 8, 30, 10, 0, 0)

    def test_chinese_date(self):
        base = datetime(2026, 9, 2)
        d = parse_date("9月5日", base=base)
        assert d == datetime(2026, 9, 5)

    def test_empty(self):
        assert parse_date(None) is None
        assert parse_date("") is None
