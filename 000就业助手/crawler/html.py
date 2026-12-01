"""静态 HTML 信息源：httpx + BeautifulSoup。"""
from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from crawler.base import BaseSource
from parser.schemas import RawJob


class HTMLSource(BaseSource):
    type = "html"

    async def fetch(self) -> list[RawJob]:
        cfg = self.config.config
        client = await self._get_client()

        await self._polite_delay()
        response = await client.get(self.source_url)
        response.raise_for_status()
        response.encoding = response.encoding or "utf-8"

        soup = BeautifulSoup(response.text, "lxml")

        list_selector = cfg.get("list_selector", "")
        title_selector = cfg.get("title_selector", "a")
        link_selector = cfg.get("link_selector", "a")
        date_selector = cfg.get("date_selector", "")
        base_url = cfg.get("base_url", self.source_url)

        nodes = soup.select(list_selector) if list_selector else soup.find_all("li")

        items: list[RawJob] = []
        for node in nodes:
            title_el = node.select_one(title_selector) if title_selector else None
            link_el = node.select_one(link_selector) if link_selector else None
            date_el = node.select_one(date_selector) if date_selector else None

            title = title_el.get_text(strip=True) if title_el else node.get_text(strip=True)
            href = link_el.get("href", "") if link_el else ""
            url = urljoin(base_url, href) if href else ""
            date_text = date_el.get_text(strip=True) if date_el else ""

            items.append(
                RawJob(
                    title=title,
                    publish_time=date_text or None,
                    original_url=url,
                    source_id=self.source_id,
                    source_url=self.source_url,
                    raw_text=title,
                )
            )
        return items
