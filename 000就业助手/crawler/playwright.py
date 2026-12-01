"""动态网页信息源：Playwright 渲染后解析。"""
from __future__ import annotations

from urllib.parse import urljoin

from crawler.base import BaseSource
from parser.schemas import RawJob


class PlaywrightSource(BaseSource):
    type = "playwright"

    async def fetch(self) -> list[RawJob]:
        cfg = self.config.config
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "Playwright 未安装，请运行 `pip install playwright && playwright install chromium`"
            ) from exc

        await self._polite_delay()
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(self.source_url, wait_until="networkidle", timeout=30000)

            list_selector = cfg.get("list_selector", "")
            title_selector = cfg.get("title_selector", "a")
            link_selector = cfg.get("link_selector", "a")
            base_url = cfg.get("base_url", self.source_url)

            nodes = await page.query_selector_all(list_selector or "li")

            items: list[RawJob] = []
            for node in nodes:
                title_el = await node.query_selector(title_selector) if title_selector else None
                link_el = await node.query_selector(link_selector) if link_selector else None

                title = (await title_el.inner_text()).strip() if title_el else (await node.inner_text()).strip()
                href = (await link_el.get_attribute("href")) if link_el else ""
                url = urljoin(base_url, href) if href else ""

                items.append(
                    RawJob(
                        title=title,
                        original_url=url,
                        source_id=self.source_id,
                        source_url=self.source_url,
                        raw_text=title,
                    )
                )
            await browser.close()
        return items
