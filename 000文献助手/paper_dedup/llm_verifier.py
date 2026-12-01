# =========================
# LLM Verification
# =========================
# 只处理 0.75 ~ 0.90 区间的疑难案例（不是第一层去重工具）。
# LLMVerifier 抽象接口，默认实现复用 rag/llm.py 的 LLMClient（DeepSeek）。
# 要求 LLM 返回严格 JSON {same_paper, confidence, reason}，
# 解析失败有兜底（正则抽取），仍失败返回 None 按"无 LLM"处理。
# =========================

from __future__ import annotations

import json
import logging
import re

logger = logging.getLogger("paper_dedup.llm")

_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)

_VERIFY_SYSTEM = (
    "You are an expert at judging whether two paper records refer to the same "
    "underlying paper (including preprint versions of a published paper). "
    "Respond with STRICT JSON only, no extra text."
)

_VERIFY_PROMPT = """\
Determine if Paper A and Paper B are the same paper (e.g. arXiv preprint and its conference version are the same paper).

Paper A:
title: {a_title}
authors: {a_authors}
abstract: {a_abstract}
year: {a_year}
venue: {a_venue}

Paper B:
title: {b_title}
authors: {b_authors}
abstract: {b_abstract}
year: {b_year}
venue: {b_venue}

Rules:
- Same research contribution with highly overlapping authors counts as the same paper, even if title/abstract wording differs and venue/year differs.
- Different papers with similar keywords must NOT be merged.
- Return strict JSON: {{"same_paper": true/false, "confidence": 0.0-1.0, "reason": "..."}}
"""


def parse_llm_json(text):
    """
    解析 LLM 返回的严格 JSON，容错处理：
        1. 直接 json.loads
        2. 用正则抽取第一个 {...} 再 loads（防 ```json 代码块 / 前后多余文字）
    全部失败返回 None。
    """
    if not text:
        return None
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass
    # 正则兜底：抽取第一个 {...}（防 ```json 代码块 / 前后多余文字）
    m = _JSON_BLOCK_RE.search(text)
    if m:
        try:
            return json.loads(m.group(0))
        except (json.JSONDecodeError, ValueError):
            pass
    return None


class LLMVerifier:
    """LLM 判定抽象接口"""

    def verify(self, paper_a, paper_b):
        """
        输入两篇论文的 dict（title/authors/abstract/year/venue），
        返回 {"same_paper": bool, "confidence": float, "reason": str}；
        不可用时返回 None。
        """
        raise NotImplementedError


class LLMClientVerifier(LLMVerifier):
    """复用 rag/llm.py 的 LLMClient（OpenAI 兼容 API，默认 DeepSeek）"""

    def __init__(self, api_key=None, base_url=None, model=None, temperature=0.0):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self._client = None
        self._failed = False

    def _ensure_client(self):
        if self._client is not None or self._failed:
            return self._client
        try:
            from rag.llm import LLMClient

            self._client = LLMClient(
                api_key=self.api_key or None,
                base_url=self.base_url or None,
                model=self.model or None,
            )
        except Exception as e:
            logger.warning("LLM 初始化失败，跳过 LLM verification: %s", e)
            self._failed = True
            self._client = None
        return self._client

    @staticmethod
    def _fmt_authors(authors):
        if isinstance(authors, list):
            return ", ".join(authors)
        return str(authors or "")

    def verify(self, paper_a, paper_b):
        client = self._ensure_client()
        if client is None:
            return None

        prompt = _VERIFY_PROMPT.format(
            a_title=paper_a.get("title", ""),
            a_authors=self._fmt_authors(paper_a.get("authors", "")),
            a_abstract=(paper_a.get("abstract") or "")[:3000],
            a_year=paper_a.get("year", ""),
            a_venue=paper_a.get("venue", ""),
            b_title=paper_b.get("title", ""),
            b_authors=self._fmt_authors(paper_b.get("authors", "")),
            b_abstract=(paper_b.get("abstract") or "")[:3000],
            b_year=paper_b.get("year", ""),
            b_venue=paper_b.get("venue", ""),
        )

        try:
            text = client.chat(prompt, system=_VERIFY_SYSTEM, temperature=self.temperature)
        except Exception as e:
            logger.warning("LLM 调用失败，本次跳过: %s", e)
            return None

        data = parse_llm_json(text)
        if data is None:
            logger.warning("LLM 返回无法解析: %r", (text or "")[:200])
            return None

        return {
            "same_paper": bool(data.get("same_paper", False)),
            "confidence": float(data.get("confidence", 0.0)),
            "reason": str(data.get("reason", "")),
        }


class FakeLLMVerifier(LLMVerifier):
    """
    测试用注入实现：same_paper 可固定，或按标题关键词返回。
    不联网。
    """

    def __init__(self, same_paper=True, confidence=0.9, reason="fake"):
        self.same_paper = same_paper
        self.confidence = confidence
        self.reason = reason

    def verify(self, paper_a, paper_b):
        return {
            "same_paper": self.same_paper,
            "confidence": self.confidence,
            "reason": self.reason,
        }


def make_llm_verifier(config):
    """
    按配置创建 LLMVerifier；llm.enabled=false 时返回 None（不联网）。

    config["llm"]: {enabled, api_key, base_url, model, temperature}
    """
    cfg = config.get("llm") or {}
    if not cfg.get("enabled"):
        return None
    return LLMClientVerifier(
        api_key=cfg.get("api_key") or None,
        base_url=cfg.get("base_url") or None,
        model=cfg.get("model") or None,
        temperature=cfg.get("temperature", 0.0),
    )
