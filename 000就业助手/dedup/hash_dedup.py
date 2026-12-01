"""内容 Hash 去重：对归一化内容生成稳定 SHA256。"""
from __future__ import annotations

import hashlib
import re


def normalize_content(text: str) -> str:
    """内容归一化：去空白、去标点、统一小写，使 hash 对排版差异不敏感。"""
    if not text:
        return ""
    text = text.lower()
    # 统一空白
    text = re.sub(r"\s+", " ", text)
    # 去除标点
    text = re.sub(r"[\W_]+", "", text)
    return text.strip()


def content_hash(text: str) -> str:
    """生成内容 SHA256 hash。"""
    return hashlib.sha256(normalize_content(text).encode("utf-8")).hexdigest()


def job_dedup_key(title: str, company: str, description: str = "") -> str:
    """招聘信息的内容去重 key：公司 + 标题 + 描述。"""
    return content_hash(f"{company}|{title}|{description}")


def event_dedup_key(title: str, company: str, location: str = "", start_time: str = "") -> str:
    """宣讲会内容去重 key。

    不包含 start_time：同一公司 + 标题 + 地点视为同一宣讲会事件，
    时间因来源更新而微调时不应产生重复。
    """
    return content_hash(f"{company}|{title}|{location}")
