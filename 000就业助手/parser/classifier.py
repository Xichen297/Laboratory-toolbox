"""分类器：薄封装 normalizer 的分类逻辑，供服务层统一调用。"""
from __future__ import annotations

from parser.normalizer import classify_category, normalize_type


class Classifier:
    """招聘信息分类器。"""

    @staticmethod
    def classify_type(raw_type: str, text: str = "") -> str:
        return normalize_type(raw_type, text)

    @staticmethod
    def classify_category(text: str, raw_category: str | list[str] = "") -> list[str]:
        return classify_category(text, raw_category)
