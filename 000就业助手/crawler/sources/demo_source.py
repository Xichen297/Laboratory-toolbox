"""Demo 信息源：生成模拟招聘信息与宣讲会，用于打通完整闭环。

第一版不绑定真实网站，用此源验证：抓取 -> 解析 -> 去重 -> 入库 -> Dashboard。
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

from crawler.base import BaseSource
from parser.schemas import RawEvent, RawJob

# 模拟数据模板：(title, company, position, type, category, location, degree, major)
_JOB_TEMPLATES: list[dict] = [
    {
        "title": "华为2027届校园招聘",
        "company": "华为",
        "position": ["AI Infra 工程师", "算子开发工程师"],
        "type": "校招",
        "category": ["AI", "AI Infra", "算子开发"],
        "locations": ["深圳", "上海", "北京"],
        "degree": ["硕士", "本科"],
        "majors": ["计算机", "通信", "人工智能"],
        "salary": "25-45K * 14",
    },
    {
        "title": "SK海力士2027届校园招聘",
        "company": "海力士",
        "position": ["芯片设计工程师", "存储算法工程师"],
        "type": "校招",
        "category": ["硬件", "芯片", "算法"],
        "locations": ["苏州", "上海"],
        "degree": ["硕士"],
        "majors": ["电子信息", "通信", "计算机"],
        "salary": "20-35K * 14",
    },
    {
        "title": "小米AI算法工程师招聘",
        "company": "小米",
        "position": ["AI算法工程师", "深度学习工程师"],
        "type": "社招",
        "category": ["AI", "算法", "大模型"],
        "locations": ["北京", "深圳"],
        "degree": ["硕士", "本科"],
        "majors": ["计算机", "人工智能", "通信"],
        "salary": "30-50K * 15",
    },
    {
        "title": "腾讯2027届校园招聘",
        "company": "腾讯",
        "position": ["大模型算法工程师", "后台开发工程师"],
        "type": "校招",
        "category": ["大模型", "算法", "软件开发"],
        "locations": ["深圳", "北京"],
        "degree": ["硕士", "本科"],
        "majors": ["计算机", "人工智能"],
        "salary": "25-45K * 16",
    },
    {
        "title": "中兴通讯2027届校园招聘",
        "company": "中兴",
        "position": ["通信算法工程师", "5G协议工程师"],
        "type": "校招",
        "category": ["通信", "算法"],
        "locations": ["深圳", "南京", "济南"],
        "degree": ["硕士", "本科"],
        "majors": ["通信", "电子信息"],
        "salary": "18-30K * 14",
    },
    {
        "title": "字节跳动算法实习生招聘",
        "company": "字节跳动",
        "position": ["推荐算法实习生"],
        "type": "实习",
        "category": ["算法", "AI"],
        "locations": ["北京", "上海"],
        "degree": ["硕士"],
        "majors": ["计算机", "人工智能"],
        "salary": "400-600/天",
    },
    {
        "title": "英伟达CUDA算子开发工程师",
        "company": "英伟达",
        "position": ["算子开发工程师", "GPU软件工程师"],
        "type": "社招",
        "category": ["算子开发", "AI Infra", "软件开发"],
        "locations": ["上海", "北京"],
        "degree": ["硕士", "本科"],
        "majors": ["计算机", "电子信息"],
        "salary": "35-60K * 15",
    },
    {
        "title": "寒武纪AI芯片软件工程师",
        "company": "寒武纪",
        "position": ["AI芯片软件工程师"],
        "type": "网申",
        "category": ["芯片", "AI", "软件开发"],
        "locations": ["北京", "上海"],
        "degree": ["硕士"],
        "majors": ["计算机", "电子信息", "通信"],
        "salary": "28-45K * 14",
    },
]

_EVENT_TEMPLATES: list[dict] = [
    {
        "title": "华为2027校园招聘宣讲会",
        "company": "华为",
        "event_type": "线下宣讲会",
        "location": "山东大学中心校区",
        "campus": "山东大学",
        "online": False,
    },
    {
        "title": "小米2027届校招线上宣讲会",
        "company": "小米",
        "event_type": "线上宣讲会",
        "location": "线上直播",
        "campus": "",
        "online": True,
    },
    {
        "title": "海力士半导体专场双选会",
        "company": "海力士",
        "event_type": "双选会",
        "location": "山东大学兴隆山校区",
        "campus": "山东大学",
        "online": False,
    },
    {
        "title": "中兴通讯校园招聘会",
        "company": "中兴",
        "event_type": "招聘会",
        "location": "山东大学中心校区",
        "campus": "山东大学",
        "online": False,
    },
]


def _stable_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DemoSource(BaseSource):
    """生成确定性的模拟数据（基于日期+索引生成稳定 hash，保证可重复去重验证）。"""

    type = "demo"

    async def fetch(self) -> list[RawJob | RawEvent]:
        count = int(self.config.config.get("count", 8))
        now = datetime.now()
        items: list[RawJob | RawEvent] = []

        # 招聘信息（确定性时间，保证重复抓取可正确去重）
        for i, tpl in enumerate(_JOB_TEMPLATES):
            publish_time = now - timedelta(hours=i * 6 + 2)
            deadline = now + timedelta(days=7 + i * 3)
            raw = RawJob(
                title=tpl["title"],
                company=tpl["company"],
                position=tpl["position"],
                type=tpl["type"],
                category=tpl["category"],
                locations=tpl["locations"],
                degree=tpl["degree"],
                majors=tpl["majors"],
                salary=tpl["salary"],
                publish_time=publish_time,
                deadline=deadline,
                source_id=self.source_id,
                source_url=self.source_url,
                original_url=f"https://example.com/job/{i}",
                description=(
                    f"{tpl['company']} {tpl['title']}。岗位方向：{'、'.join(tpl['position'])}。"
                    f"工作地点：{'、'.join(tpl['locations'])}。"
                    f"学历要求：{'、'.join(tpl['degree'])}。专业要求：{'、'.join(tpl['majors'])}。"
                ),
                requirements=[
                    f"学历要求：{'、'.join(tpl['degree'])}",
                    f"专业要求：{'、'.join(tpl['majors'])}",
                    f"工作地点：{'、'.join(tpl['locations'])}",
                ],
                raw_text=f"{tpl['title']} {tpl['company']} {' '.join(tpl['position'])}",
            )
            items.append(raw)

        # 宣讲会（确定性时间）
        for i, tpl in enumerate(_EVENT_TEMPLATES):
            start = now + timedelta(days=i * 2, hours=14 + i)
            event = RawEvent(
                title=tpl["title"],
                company=tpl["company"],
                event_type=tpl["event_type"],
                start_time=start,
                end_time=start + timedelta(hours=2),
                location=tpl["location"],
                campus=tpl["campus"],
                online=tpl["online"],
                source_id=self.source_id,
                source_url=self.source_url,
                registration_url=f"https://example.com/register/{i}",
                description=f"{tpl['company']} {tpl['title']}，地点：{tpl['location']}",
                raw_text=f"{tpl['title']} {tpl['company']}",
            )
            items.append(event)

        return items
