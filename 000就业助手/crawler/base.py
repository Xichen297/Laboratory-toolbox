"""信息源基类。

所有信息源（demo/html/rss/api/playwright）继承 BaseSource，实现 fetch/parse/normalize。
单个信息源失败不应影响整体任务，异常由上层 crawler_service 捕获。
"""
from __future__ import annotations

import abc
import asyncio
import random
from dataclasses import dataclass, field
from typing import Any

import httpx

from parser.schemas import RawEvent, RawJob

# 通用 User-Agent
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# 请求频率控制（秒）
DEFAULT_DELAY_RANGE = (1.0, 3.0)


@dataclass
class SourceConfig:
    """信息源配置对象，从 sources.yaml 的单个条目映射而来。"""

    id: str
    name: str = ""
    enabled: bool = True
    type: str = "html"
    url: str = ""
    interval: int = 60
    category: str = "校招"
    config: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SourceConfig":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            enabled=data.get("enabled", True),
            type=data.get("type", "html"),
            url=data.get("url", ""),
            interval=data.get("interval", 60),
            category=data.get("category", "校招"),
            config=data.get("config", {}),
        )


class BaseSource(abc.ABC):
    """信息源抽象基类。"""

    type: str = "base"

    def __init__(self, config: SourceConfig):
        self.config = config
        self._client: httpx.AsyncClient | None = None

    @property
    def source_id(self) -> str:
        return self.config.id

    @property
    def source_url(self) -> str:
        return self.config.url

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers=DEFAULT_HEADERS,
                timeout=httpx.Timeout(20.0),
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _polite_delay(self) -> None:
        """请求间隔控制，遵守频率限制。"""
        await asyncio.sleep(random.uniform(*DEFAULT_DELAY_RANGE))

    @abc.abstractmethod
    async def fetch(self) -> list[RawJob | RawEvent]:
        """抓取并返回原始数据列表。"""
        raise NotImplementedError

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()
