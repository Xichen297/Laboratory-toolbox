"""API 信息源：httpx 请求 JSON 接口。"""
from __future__ import annotations

from crawler.base import BaseSource
from parser.schemas import RawJob


class APISource(BaseSource):
    type = "api"

    async def fetch(self) -> list[RawJob]:
        cfg = self.config.config
        client = await self._get_client()

        await self._polite_delay()
        response = await client.get(
            self.source_url,
            headers=cfg.get("headers") or None,
            params=cfg.get("params") or None,
        )
        response.raise_for_status()
        data = response.json()

        items: list[RawJob] = []
        # 支持两种结构：{"items": [...]} 或直接 [...]
        raw_items = data.get("items", data) if isinstance(data, dict) else data
        if not isinstance(raw_items, list):
            raw_items = [raw_items]

        for entry in raw_items:
            items.append(
                RawJob(
                    title=entry.get("title", entry.get("name", "")),
                    company=entry.get("company", ""),
                    position=entry.get("position", ""),
                    type=entry.get("type", ""),
                    locations=entry.get("locations", entry.get("location", "")),
                    publish_time=entry.get("publish_time", entry.get("date", None)),
                    deadline=entry.get("deadline", None),
                    original_url=entry.get("url", entry.get("link", "")),
                    description=entry.get("description", entry.get("summary", "")),
                    source_id=self.source_id,
                    source_url=self.source_url,
                    raw_text=str(entry),
                )
            )
        return items
