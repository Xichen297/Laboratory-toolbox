"""27 届校园招聘信息汇总（101.132.173.68）信息源。

页面主体数据以 `const RAW_DATA = [...]` 直接内嵌在 HTML 中，
无需执行 JS 或调用额外接口。本爬虫读取该数组并转换为 RawJob。

配置示例：
    - id: campus_recruit_hub
      type: campus_recruit
      url: http://101.132.173.68/campus/campus_recruit.html
      config:
        include_commercial: false   # 是否收录“商业化”广告位数据
"""
from __future__ import annotations

import json
import re
from datetime import datetime

from crawler.base import BaseSource
from parser.normalizer import parse_date
from parser.schemas import RawJob


def _parse_raw_data(text: str) -> list[dict]:
    """提取页面中的 RAW_DATA JavaScript 数组。"""
    marker = "const RAW_DATA"
    start = text.find(marker)
    if start == -1:
        return []
    start = text.find("[", start)
    if start == -1:
        return []
    end = text.find("];", start)
    if end == -1:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _split_values(value: str) -> list[str]:
    """拆分岗位/城市字段，同时去掉末尾的“等”等噪声。"""
    if not value:
        return []
    parts = re.split(r"[,，、;；]+", value.strip())
    result: list[str] = []
    for part in parts:
        part = part.strip("·- ").rstrip("等")
        if part and part not in result:
            result.append(part)
    return result


def _batch_to_type(batch: str) -> str:
    if "实习" in batch:
        return "实习"
    return "校招"


def _parse_date_value(value: str | None) -> datetime | None:
    if not value or value in {"招满为止", "招满即止", "尽快投递"}:
        return None
    return parse_date(value)


class CampusRecruitSource(BaseSource):
    type = "campus_recruit"

    async def fetch(self) -> list[RawJob]:
        cfg = self.config.config
        client = await self._get_client()

        await self._polite_delay()
        resp = await client.get(self.source_url)
        resp.raise_for_status()

        include_commercial = bool(cfg.get("include_commercial", False))
        items: list[RawJob] = []
        for entry in _parse_raw_data(resp.text):
            if entry.get("isCommercial") and not include_commercial:
                continue

            company = (entry.get("company") or "").strip()
            positions = _split_values(entry.get("positions") or "")
            if not company or not positions:
                continue

            batch = (entry.get("batch") or "").strip()
            locations = _split_values(entry.get("location") or "")
            industry = (entry.get("industry") or "").strip()
            nature = (entry.get("nature") or "").strip()
            source_link = (entry.get("sourceLink") or "").strip()
            app_link = (entry.get("appLink") or "").strip()
            description = (entry.get("evaluation") or "").strip()
            deadline_text = (entry.get("deadline") or "").strip()
            publish_text = entry.get("fullDate") or entry.get("updateDate")

            title = f"{batch}校园招聘" if batch else company
            position_details = [
                {
                    "name": name,
                    "location": " / ".join(locations),
                    "type": _batch_to_type(batch),
                    "batch": batch,
                    "industry": industry,
                    "nature": nature,
                    "url": app_link or source_link,
                }
                for name in positions
            ]
            raw_text = "\n".join(
                filter(
                    None,
                    [
                        company,
                        batch,
                        "岗位：" + "、".join(positions),
                        "城市：" + "、".join(locations),
                        "行业：" + industry,
                        "企业性质：" + nature,
                        "简介：" + description,
                        "截止时间：" + deadline_text,
                    ],
                )
            )

            items.append(
                RawJob(
                    title=title,
                    company=company,
                    position=positions,
                    position_details=position_details,
                    type=_batch_to_type(batch),
                    description=description,
                    locations=locations,
                    publish_time=_parse_date_value(publish_text),
                    deadline=_parse_date_value(deadline_text),
                    source_id=self.source_id,
                    source_url=self.source_url,
                    original_url=source_link or app_link,
                    application_url=app_link,
                    raw_text=raw_text,
                    extra={
                        "batch": batch,
                        "industry": industry,
                        "nature": nature,
                    },
                )
            )
        return items
