"""LLM 结构化解析器：从招聘公告文本中提取结构化字段。

使用 OpenAI-compatible API，不绑定具体供应商。
LLM 失败时返回 None，由调用方回退到规则解析，绝不丢失原始信息。
"""
from __future__ import annotations

import json
import re

from backend.config import settings
from parser.schemas import LLMJobExtraction

_SYSTEM_PROMPT = """你是招聘信息结构化提取助手。请从用户提供的招聘公告文本中提取字段，并严格输出 JSON。

输出字段：
{
  "company": "公司名称",
  "title": "招聘标题",
  "position": ["岗位名称1", "岗位名称2"],
  "type": "校招/社招/实习/网申/其他",
  "category": ["AI", "大模型", "AI Infra", "算子开发", "算法", "通信", "软件开发", "硬件", "芯片"],
  "locations": ["工作城市"],
  "degree": ["学历要求，如 硕士"],
  "majors": ["专业要求，如 计算机"],
  "deadline": "截止日期，格式 YYYY-MM-DD 或空字符串",
  "publish_time": "发布时间，格式 YYYY-MM-DD 或空字符串",
  "event_time": "宣讲会时间（如有）",
  "event_location": "宣讲会地点（如有）",
  "requirements": ["任职要求要点"]
}

规则：
1. 只输出 JSON，不要输出任何其他文字或 markdown。
2. 无法确定的字段填空字符串或空数组。
3. category 只能从给定枚举中选择。
"""


class LLMExtractor:
    """基于 OpenAI-compatible API 的结构化提取器。"""

    def __init__(self) -> None:
        self.enabled = settings.llm_enabled

    async def extract(self, text: str) -> LLMJobExtraction | None:
        """从文本提取结构化招聘信息；失败返回 None。"""
        if not self.enabled or not text.strip():
            return None
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
            )
            response = await client.chat.completions.create(
                model=settings.llm_model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": text[:6000]},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or ""
            data = self._parse_json(content)
            return LLMJobExtraction(**data)
        except Exception as exc:  # noqa: BLE001 —— 任何 LLM 失败都回退规则解析
            from loguru import logger

            logger.bind(parser=True).warning(f"LLM 解析失败，回退规则解析: {exc}")
            return None

    @staticmethod
    def _parse_json(content: str) -> dict:
        """从可能含 markdown 代码块的输出中提取 JSON。"""
        content = content.strip()
        # 去掉 ```json ... ``` 包裹
        m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", content, re.DOTALL)
        if m:
            content = m.group(1)
        # 提取第一个 { ... }
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1:
            content = content[start : end + 1]
        return json.loads(content)
