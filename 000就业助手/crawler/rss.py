"""RSS 信息源：使用 feedparser 解析。"""
from __future__ import annotations

import asyncio

import feedparser

from crawler.base import BaseSource
from parser.schemas import RawJob


class RSSSource(BaseSource):
    type = "rss"

    async def fetch(self) -> list[RawJob]:
        def _parse() -> list[RawJob]:
            items: list[RawJob] = []
            feed = feedparser.parse(self.source_url)
            for entry in feed.entries:
                items.append(
                    RawJob(
                        title=getattr(entry, "title", ""),
                        company="",  # 后续由解析器/LLM 补充
                        description=getattr(entry, "summary", "") or getattr(entry, "description", ""),
                        publish_time=getattr(entry, "published", None)
                        or getattr(entry, "updated", None),
                        original_url=getattr(entry, "link", ""),
                        source_id=self.source_id,
                        source_url=self.source_url,
                        raw_text=(
                            f"{getattr(entry, 'title', '')} "
                            f"{getattr(entry, 'summary', '') or getattr(entry, 'description', '')}"
                        ),
                    )
                )
            return items

        await self._polite_delay()
        return await asyncio.to_thread(_parse)
