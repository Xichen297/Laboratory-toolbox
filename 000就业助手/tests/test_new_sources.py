"""新信息源解析测试：campus_recruit 汇总源与 dlmu 详情解析。"""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from crawler.base import SourceConfig
from crawler.sources.campus_recruit import (
    CampusRecruitSource,
    _batch_to_type,
    _parse_raw_data,
    _split_values,
)
from crawler.sources.dlmu import DlmuSource, _parse_event_time
from parser.schemas import RawJob


def test_parse_raw_data_returns_objects():
    html = (
        '<script>const RAW_DATA = [{"company":"华为2027校园招聘","positions":"AI Infra,算法工程师",'
        '"location":"深圳,上海","fullDate":"2026-09-01","batch":"27届秋招","isCommercial":false}];'
        '</script>'
    )
    data = _parse_raw_data(html)
    assert len(data) == 1
    assert data[0]["company"].startswith("华为")


def test_split_values_and_batch():
    assert _split_values("算法工程师、大模型，后端/前端等") == ["算法工程师", "大模型", "后端/前端"]
    assert _batch_to_type("27届实习") == "实习"
    assert _batch_to_type("27届秋招") == "校招"


@pytest.mark.asyncio
async def test_campus_recruit_fetch(monkeypatch):
    payload = [
        {
            "company": "小红书2027届校园招聘",
            "batch": "27届秋招",
            "location": "北京、上海",
            "positions": "推荐算法、AI Agent",
            "sourceLink": "https://example.com/source",
            "appLink": "https://example.com/apply",
            "evaluation": "平台公司",
            "industry": "互联网/科技",
            "nature": "民营企业",
            "fullDate": "2026-09-01",
            "deadline": "招满为止",
            "isCommercial": False,
        },
        {
            "company": "广告公司",
            "positions": "广告岗位",
            "isCommercial": True,
        },
    ]
    html = "const RAW_DATA = " + json.dumps(payload, ensure_ascii=False) + ";"

    async def handler(request):
        return httpx.Response(200, text=html, request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    source = CampusRecruitSource(
        SourceConfig(
            id="hub",
            name="hub",
            type="campus_recruit",
            url="http://example.com",
            category="校招",
        )
    )
    source._client = client
    async def no_delay():
        return None

    monkeypatch.setattr(source, "_polite_delay", no_delay)
    try:
        items = await source.fetch()
    finally:
        await client.aclose()

    assert len(items) == 1
    item = items[0]
    assert item.company == "小红书2027届校园招聘"
    assert item.position == ["推荐算法", "AI Agent"]
    assert item.application_url == "https://example.com/apply"


def test_dlmu_parse_job_detail():
    html = """
    <div class="details-title">
      <h5>某公司2027届校园招聘简章</h5>
      <a class="name">某公司</a>
      <span class="expired_time">过期时间：2026-12-01</span>
      <div class="operation">发布时间：2026-09-01 10:00</div>
    </div>
    <div class="details-table"><table><tbody><tr>
      <td><div class="cell">01</div></td>
      <td><div class="cell"><div class="info-text">
        <a class="text-primary" title="算法工程师" href="/job/view/id/1">算法工程师</a>
        <ul><li class="text-warning"><b>25-40K</b></li><li>上海市</li><li>全职</li><li>硕士</li></ul>
      </div></div></td>
      <td><div class="middle-container"><div title="计算机"><span>计算机</span></div></div></td>
    </tr></tbody></table></div>
    """
    raw = RawJob(
        title="某公司2027届校园招聘简章",
        original_url="https://myjob.dlmu.edu.cn/campus/view/id/1",
    )
    source = DlmuSource(
        SourceConfig(id="dlmu", name="dlmu", type="dlmu", url="https://myjob.dlmu.edu.cn")
    )
    parsed = source._parse_job_detail(html, raw, "https://myjob.dlmu.edu.cn")
    assert parsed.company == "某公司"
    assert parsed.position == ["算法工程师"]
    assert parsed.locations == ["上海市"]
    assert parsed.degree == ["硕士"]
    assert parsed.salary == "25-40K"


def test_parse_event_time():
    start, end = _parse_event_time("2026-09-02 14:00-15:30（周三）")
    assert start is not None
    assert start.hour == 14
    assert end is not None
    assert end.minute == 30
