"""大连海事大学就业信息网（myjob.dlmu.edu.cn）信息源。

该网站列表数据采用「base64 + zlib 压缩 + 多层 view 标记」的方式嵌入页面，
由前端 JS 解码渲染。本爬虫在 Python 侧完成同样的解码，再解析 HTML 片段。

栏目（sections）：
- /teachin/index  宣讲会  -> RawEvent
- /campus/index   招聘信息 -> RawJob
- /jobfair/index  招聘会  -> RawEvent
"""
from __future__ import annotations

import asyncio
import base64
import re
import zlib
from datetime import datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from crawler.base import BaseSource
from parser.schemas import RawEvent, RawJob

# 各栏目默认配置
_DEFAULT_SECTIONS = [
    {"path": "/teachin/index", "kind": "event", "event_type": "宣讲会", "pages": 3},
    {"path": "/campus/index", "kind": "job", "category": "校招", "pages": 3},
    {"path": "/jobfair/index", "kind": "event", "event_type": "招聘会", "pages": 1},
]


def _decode_page(text: str) -> str:
    """解码页面内嵌的列表数据：base64 -> zlib -> view 递归 base64。"""
    m = re.search(r'unzip\("([^"]+)"\)', text)
    if not m:
        return ""
    try:
        s = zlib.decompress(base64.b64decode(m.group(1))).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return ""
    for _ in range(6):
        mm = re.match(r"view\dd\s*(.*)", s.strip(), re.S)
        if not mm:
            break
        try:
            s = base64.b64decode(mm.group(1).strip()).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            break
    return s


def _page_template(html: str) -> str:
    """从解码后的列表页提取分页 URL 模板（任意含 page/N 的链接）。"""
    soup = BeautifulSoup(html, "lxml")
    for a in soup.select("a[href*='page/']"):
        href = a.get("href", "")
        if href:
            return href
    return ""


def _parse_event_time(text: str) -> tuple[datetime | None, datetime | None]:
    """解析「2026-09-02 14:00-15:30（周三）」为起止时间。"""
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s*-\s*(\d{2}:\d{2})", text)
    if not m:
        # 仅有日期无具体时间
        m2 = re.search(r"(\d{4}-\d{2}-\d{2})", text)
        if m2:
            d = datetime.strptime(m2.group(1), "%Y-%m-%d")
            return d, None
        return None, None
    day = m.group(1)
    try:
        start = datetime.strptime(f"{day} {m.group(2)}", "%Y-%m-%d %H:%M")
        end = datetime.strptime(f"{day} {m.group(3)}", "%Y-%m-%d %H:%M")
        return start, end
    except ValueError:
        return None, None


def _parse_datetime_text(text: str) -> datetime | None:
    """从文本中提取日期，优先带时间的完整格式。"""
    if isinstance(text, datetime):
        return text
    text = str(text or "")
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?", text)
    if not m:
        m = re.search(r"(\d{4})/(\d{1,2})/(\d{1,2})", text)
    if not m:
        return None
    try:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hour = int(m.group(4)) if m.group(4) else 0
        minute = int(m.group(5)) if m.group(5) else 0
        return datetime(year, month, day, hour, minute)
    except ValueError:
        return None


def _decode_detail_content(text: str) -> str:
    """解码招聘详情页通过 Base64.decode(unzip(...).substr(n)).substr(m) 注入的正文。"""
    m = re.search(
        r'Base64\.decode\(unzip\("([^"]+)"\)\.substr\((\d+)\)\)\.substr\((\d+)\)',
        text,
    )
    if not m:
        return ""
    try:
        packed = zlib.decompress(base64.b64decode(m.group(1))).decode("utf-8", "replace")
        decoded = base64.b64decode(packed[int(m.group(2)):]).decode("utf-8", "replace")
        decoded = decoded[int(m.group(3)):]
    except Exception:  # noqa: BLE001
        return ""
    soup = BeautifulSoup(decoded, "lxml")
    return re.sub(r"\n{3,}", "\n\n", soup.get_text("\n", strip=True)).strip()


_DEGREE_WORDS = ("博士", "硕士", "研究生", "本科", "学士", "大专", "专科")


def _classify_position_fields(values: list[str]) -> dict[str, str]:
    """把详情页岗位 <li> 的文本分拣为薪资/地点/工作性质/学历。"""
    result = {"salary": "", "location": "", "type": "", "degree": ""}
    for value in values:
        value = value.strip()
        if not value:
            continue
        if re.search(r"\d", value) and any(k in value for k in ("-", "元", "K", "k")):
            result["salary"] = value
        elif any(k in value for k in _DEGREE_WORDS):
            result["degree"] = value
        elif value in {"全职", "兼职", "实习", "全职/实习", "临时"}:
            result["type"] = value
        elif any(k in value for k in ("市", "省", "全国", "线上", "远程", "区", "县")):
            result["location"] = value
    return result


class DlmuSource(BaseSource):
    type = "dlmu"

    def _sections(self) -> list[dict]:
        return self.config.config.get("sections") or _DEFAULT_SECTIONS

    async def fetch(self) -> list[RawJob | RawEvent]:
        client = await self._get_client()
        base = self.config.url.rstrip("/") or "https://myjob.dlmu.edu.cn"
        items: list[RawJob | RawEvent] = []
        jobs: list[RawJob] = []

        for section in self._sections():
            path = section.get("path", "")
            pages = max(1, int(section.get("pages", 1)))

            # 第一页：解析数据并获取分页模板
            first_url = f"{base}{path}"
            try:
                await self._polite_delay()
                resp = await client.get(first_url)
                resp.raise_for_status()
                html = _decode_page(resp.text)
            except Exception as exc:  # noqa: BLE001
                self._log_failure(first_url, exc)
                continue
            parsed = self._parse_section(html, section, base)
            if section.get("kind") == "job":
                jobs.extend(parsed)
            else:
                items.extend(parsed)

            template = _page_template(html)
            for page in range(2, pages + 1):
                if not template:
                    break
                url = urljoin(base, re.sub(r"page/\d+", f"page/{page}", template))
                try:
                    await self._polite_delay()
                    resp = await client.get(url)
                    resp.raise_for_status()
                    html = _decode_page(resp.text)
                    parsed = self._parse_section(html, section, base)
                    if section.get("kind") == "job":
                        jobs.extend(parsed)
                    else:
                        items.extend(parsed)
                except Exception as exc:  # noqa: BLE001
                    self._log_failure(url, exc)
                    break

        # 招聘公告只给标题，岗位和薪资等位于详情页，逐条抓取补全。
        if jobs and self.config.config.get("detail", True):
            jobs = await self._enrich_job_details(jobs, client, base)

        items.extend(jobs)
        return items

    def _parse_section(
        self, html: str, section: dict, base: str
    ) -> list[RawJob | RawEvent]:
        if section.get("kind") == "event":
            return self._parse_events(html, section, base)
        return self._parse_jobs(html, section, base)

    @staticmethod
    def _log_failure(url: str, exc: Exception) -> None:
        from loguru import logger

        logger.bind(crawler=True).warning(f"[dlmu] 抓取 {url} 失败: {exc}")

    # ------------------------------------------------------------ jobs
    def _parse_jobs(self, html: str, section: dict, base: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        jobs: list[RawJob] = []
        for ul in soup.select("ul.infoList"):
            a = ul.select_one("li.span7 a") or ul.select_one("a[href*='/campus/view/']")
            if not a:
                continue
            title = a.get("title") or a.get_text(strip=True)
            href = a.get("href", "")
            time_el = ul.select_one("li.span4")
            publish = time_el.get_text(strip=True) if time_el else ""
            jobs.append(
                RawJob(
                    title=title,
                    type=section.get("category", "校招"),
                    publish_time=publish or None,
                    original_url=urljoin(base, href),
                    source_id=self.source_id,
                    source_url=self.source_url,
                    raw_text=title,
                )
            )
        return jobs

    async def _enrich_job_details(
        self, jobs: list[RawJob], client: httpx.AsyncClient, base: str
    ) -> list[RawJob]:
        """并发抓取招聘详情页，把职位列表补到 RawJob 中。失败时保留列表页信息。"""
        concurrency = max(1, min(8, int(self.config.config.get("detail_concurrency", 4))))
        semaphore = asyncio.Semaphore(concurrency)

        # 按 URL 去重，避免多页之间重复请求
        unique_jobs: list[RawJob] = []
        seen_urls: set[str] = set()
        for job in jobs:
            if job.original_url and job.original_url not in seen_urls:
                seen_urls.add(job.original_url)
                unique_jobs.append(job)
            elif not job.original_url:
                unique_jobs.append(job)

        async def fetch_one(job: RawJob) -> RawJob:
            if not job.original_url:
                return job
            async with semaphore:
                try:
                    await self._polite_delay()
                    resp = await client.get(job.original_url)
                    resp.raise_for_status()
                    return self._parse_job_detail(resp.text, job, base)
                except Exception as exc:  # noqa: BLE001
                    self._log_failure(job.original_url, exc)
                    return job

        return list(await asyncio.gather(*(fetch_one(job) for job in unique_jobs)))

    def _parse_job_detail(self, text: str, raw: RawJob, base: str) -> RawJob:
        """解析 /campus/view 详情页，提取企业、职位明细、截止时间等。"""
        soup = BeautifulSoup(text, "lxml")

        title_el = soup.select_one(".details-title h5")
        company_el = soup.select_one(".details-title a.name")
        title = title_el.get_text(strip=True) if title_el else raw.title
        company = company_el.get_text(strip=True) if company_el else raw.company

        publish_text = soup.select_one(".details-title .operation")
        publish_text = publish_text.get_text(" ", strip=True) if publish_text else text
        publish = _parse_datetime_text(publish_text) or _parse_datetime_text(raw.publish_time or "")

        deadline_el = soup.select_one(".expired_time")
        deadline = _parse_datetime_text(deadline_el.get_text(" ", strip=True)) if deadline_el else None
        deadline = deadline or _parse_datetime_text(raw.deadline or "")

        position_details: list[dict] = []
        for tr in soup.select(".details-table tbody tr"):
            name_el = tr.select_one("a[href*='/job/view/']")
            if not name_el:
                continue
            name = (name_el.get("title") or name_el.get_text(strip=True)).strip()
            values = [li.get_text(" ", strip=True) for li in tr.select("ul li")]
            fields = _classify_position_fields(values)
            major_el = tr.select_one(".middle-container")
            major = major_el.get_text(" ", strip=True) if major_el else ""
            href = name_el.get("href", "")
            position_details.append(
                {
                    "name": name,
                    "salary": fields["salary"],
                    "location": fields["location"],
                    "type": fields["type"],
                    "degree": fields["degree"],
                    "major": major,
                    "url": urljoin(base, href) if href else "",
                }
            )

        names = list(dict.fromkeys(d["name"] for d in position_details if d["name"]))
        locations = list(dict.fromkeys(d["location"] for d in position_details if d["location"]))
        degrees = list(dict.fromkeys(d["degree"] for d in position_details if d["degree"]))
        majors = list(dict.fromkeys(d["major"] for d in position_details if d["major"]))
        salaries = list(dict.fromkeys(d["salary"] for d in position_details if d["salary"]))

        description = _decode_detail_content(text)
        raw_text = "\n".join(
            [
                title,
                f"公司：{company}".strip("："),
                description,
                *(
                    f"{d['name']} | {d['salary']} | {d['location']} | {d['degree']} | {d['major']}"
                    for d in position_details
                ),
            ]
        ).strip()

        return raw.model_copy(
            update={
                "title": title or raw.title,
                "company": company or raw.company,
                "position": names or raw.position or ([raw.title] if raw.title else []),
                "position_details": position_details,
                "description": description or raw.description,
                "locations": locations,
                "degree": degrees,
                "majors": majors,
                "salary": " / ".join(salaries),
                "publish_time": publish,
                "deadline": deadline,
                "raw_text": raw_text,
            }
        )

    # ------------------------------------------------------------ events
    def _parse_events(self, html: str, section: dict, base: str) -> list[RawEvent]:
        soup = BeautifulSoup(html, "lxml")
        events: list[RawEvent] = []
        for ul in soup.select("ul.infoList"):
            a = ul.select_one("li.span9 a")
            if not a:
                continue
            title = a.get("title") or a.get_text(strip=True)
            href = a.get("href", "")

            # 地点：宣讲会为 li.span5，招聘会为 li.span4
            loc_el = ul.select_one("li.span5") or ul.select_one("li.span4")
            location = loc_el.get_text(strip=True) if loc_el else ""

            # 时间：宣讲会为 li.span3，招聘会为 li.span8
            time_el = ul.select_one("li.span3") or ul.select_one("li.span8")
            time_text = time_el.get_text(strip=True) if time_el else ""
            start, end = _parse_event_time(time_text)

            events.append(
                RawEvent(
                    title=title,
                    event_type=section.get("event_type", "宣讲会"),
                    start_time=start,
                    end_time=end,
                    location=location,
                    source_id=self.source_id,
                    source_url=self.source_url,
                    registration_url=urljoin(base, href),
                    raw_text=title,
                )
            )
        return events
