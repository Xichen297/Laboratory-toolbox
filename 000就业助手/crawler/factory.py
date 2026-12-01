"""信息源工厂：根据类型创建对应的 Source 实例。"""
from __future__ import annotations

from crawler.api import APISource
from crawler.base import BaseSource, SourceConfig
from crawler.html import HTMLSource
from crawler.playwright import PlaywrightSource
from crawler.rss import RSSSource
from crawler.sources.campus_recruit import CampusRecruitSource
from crawler.sources.demo_source import DemoSource

# 内置类型注册表
_REGISTRY: dict[str, type[BaseSource]] = {
    "demo": DemoSource,
    "html": HTMLSource,
    "rss": RSSSource,
    "api": APISource,
    "playwright": PlaywrightSource,
    "campus_recruit": CampusRecruitSource,
}


def register_source(source_type: str, cls: type[BaseSource]) -> None:
    """注册自定义信息源类型。"""
    _REGISTRY[source_type] = cls


def create_source(config: SourceConfig) -> BaseSource:
    cls = _REGISTRY.get(config.type)
    if cls is None:
        # 尝试动态导入 crawler/sources/{type}.py
        cls = _load_custom_source(config.type)
    if cls is None:
        raise ValueError(f"未知的信息源类型: {config.type}")
    return cls(config)


def _load_custom_source(source_type: str) -> type[BaseSource] | None:
    """从 crawler/sources/{type}.py 动态加载自定义信息源。"""
    import importlib

    try:
        module = importlib.import_module(f"crawler.sources.{source_type}")
    except ModuleNotFoundError:
        return None
    # 约定：模块中定义名为 {Type}Source 的类
    class_name = f"{source_type[0].upper()}{source_type[1:]}Source"
    cls = getattr(module, class_name, None)
    if cls is None:
        # 否则取模块中第一个 BaseSource 子类
        for attr in dir(module):
            obj = getattr(module, attr)
            if isinstance(obj, type) and issubclass(obj, BaseSource) and obj is not BaseSource:
                return obj
    return cls
