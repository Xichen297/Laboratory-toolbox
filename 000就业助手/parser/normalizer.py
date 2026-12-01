"""归一化器：将 RawJob/RawEvent 统一为可入库的结构化数据。"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from parser.schemas import RawEvent, RawJob

# 公司名后缀清洗
_COMPANY_SUFFIXES = [
    "有限公司", "股份有限公司", "有限责任公司", "集团", "集团股份有限公司",
    "（中国）", "(中国)", "中国", "科技", "技术", "招聘", "校园招聘",
    "2027届", "2026届", "2025届",
]
_COMPANY_SUFFIX_RE = re.compile("|".join(map(re.escape, _COMPANY_SUFFIXES)))

# 招聘类型关键词
_TYPE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("实习", ("实习", "intern", "Intern", "实习生")),
    ("社招", ("社招", "社会招聘", "社会招募", "经验", "Senior", "高级")),
    ("网申", ("网申", "在线申请", "online application", "Online")),
    ("校招", ("校招", "校园招聘", "应届", "2027届", "2026届", "2025届", "毕业生", "管培生")),
]

# 岗位方向分类
_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("大模型", ("大模型", "LLM", "GPT", "NLP", "自然语言")),
    ("AI Infra", ("AI Infra", "AI基础设施", "训练", "推理", "CUDA", "GPU", "分布式训练")),
    ("算子开发", ("算子", "kernel", "Kernel")),
    ("算法", ("算法", "Algorithm", "深度学习", "机器学习", "推荐")),
    ("通信", ("通信", "5G", "4G", "协议", "无线", "信号处理", "射频")),
    ("软件开发", ("软件开发", "后端", "前端", "Java", "Python", "C++", "Go", "嵌入式")),
    ("硬件", ("硬件", "电路", "PCB", "FPGA", "模拟", "数字")),
    ("芯片", ("芯片", "IC", "半导体", "SoC", "存储", "存储芯片")),
    ("AI", ("AI", "人工智能", "机器学习", "深度学习", "计算机视觉", "CV")),
]

# 学历关键词
_DEGREE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("博士", ("博士", "PhD", "Ph.D", "博士后")),
    ("硕士", ("硕士", "研究生", "Master", "硕士及以上")),
    ("本科", ("本科", "学士", "Bachelor", "本科及以上")),
    ("大专", ("大专", "专科")),
]

# 日期解析模式
_DATE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})"), "ymd"),
    (re.compile(r"(\d{4})[/](\d{1,2})[/](\d{1,2})"), "ymd"),
    (re.compile(r"(\d{4})[-/年](\d{1,2})月?"), "ym"),
    (re.compile(r"(\d{1,2})月(\d{1,2})日"), "md"),
]

_TYPE_VALUES = {"校招", "社招", "实习", "网申", "其他"}
_CATEGORY_VALUES = {"AI", "大模型", "AI Infra", "算子开发", "算法", "通信", "软件开发", "硬件", "芯片", "其他"}


def clean_company(name: str) -> str:
    """清洗公司名称：去除招聘后缀、统一常见变体。"""
    if not name:
        return ""
    name = name.strip()
    # 常见简称映射
    aliases = {
        "华为技术": "华为",
        "深圳市腾讯计算机系统": "腾讯",
        "北京小米科技": "小米",
        "中兴通讯股份": "中兴",
        "SK海力士半导体": "海力士",
        "海力士半导体": "海力士",
    }
    for k, v in aliases.items():
        if name.startswith(k):
            return v
    # 去掉「XX招聘」等
    name = re.sub(r"(校园|社会)?招聘(公告|信息)?$", "", name)
    # 去掉批次和年份后缀，例如「MDPI2026」「2027凯泉校招」
    name = re.sub(r"(20\d{2}届?|校招|秋招|春招|补招)$", "", name)
    # 去掉括号内容（如「腾讯科技（深圳）有限公司」中的城市标记）
    name = re.sub(r"[（(][^）)]*[）)]", "", name)
    name = _COMPANY_SUFFIX_RE.sub("", name)
    return name.strip() or name.strip()


def normalize_type(raw_type: str, text: str = "") -> str:
    """归一化招聘类型。"""
    combined = f"{raw_type} {text}"
    for t, keywords in _TYPE_RULES:
        if any(k in combined for k in keywords):
            return t
    if raw_type and raw_type in _TYPE_VALUES:
        return raw_type
    return "其他"


def classify_category(text: str, raw_category: str | list[str] = "") -> list[str]:
    """根据文本分类岗位方向。"""
    cats: list[str] = []
    if isinstance(raw_category, list):
        cats.extend(raw_category)
    elif raw_category:
        cats.append(raw_category)

    combined = text or ""
    for cat, keywords in _CATEGORY_RULES:
        if any(k in combined for k in keywords):
            cats.append(cat)

    # 去重、过滤非法值、补默认
    result = []
    for c in cats:
        c = c.strip()
        if c in _CATEGORY_VALUES and c not in result:
            result.append(c)
    if not result:
        result.append("其他")
    return result


def normalize_degree(text: str, raw_degree: str | list[str] = "") -> list[str]:
    degrees: list[str] = []
    if isinstance(raw_degree, list):
        degrees.extend(raw_degree)
    elif raw_degree:
        degrees.append(raw_degree)
    combined = text or ""
    for d, keywords in _DEGREE_RULES:
        if any(k in combined for k in keywords) or any(k in " ".join(degrees) for k in keywords):
            degrees.append(d)
    result = []
    for d in degrees:
        if d not in result:
            result.append(d)
    return result


def parse_date(text: str | datetime | None, *, base: datetime | None = None) -> datetime | None:
    """解析日期字符串，支持多种格式；返回 datetime 或 None。"""
    if text is None or text == "":
        return None
    if isinstance(text, datetime):
        return text
    if isinstance(text, (int, float)):
        return datetime.fromtimestamp(text)

    base = base or datetime.now()
    s = str(text).strip()

    # 相对时间
    rel = re.search(r"(\d+)\s*(天|小时|分钟)前", s)
    if rel:
        n = int(rel.group(1))
        unit = rel.group(2)
        if unit == "天":
            return base - timedelta(days=n)
        if unit == "小时":
            return base - timedelta(hours=n)
        return base - timedelta(minutes=n)
    if "昨天" in s:
        return base - timedelta(days=1)
    if "今天" in s:
        return base

    # 绝对日期
    for pattern, kind in _DATE_PATTERNS:
        m = pattern.search(s)
        if m:
            try:
                if kind == "ymd":
                    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    return datetime(y, mo, d)
                if kind == "ym":
                    y, mo = int(m.group(1)), int(m.group(2))
                    return datetime(y, mo, 1)
                if kind == "md":
                    mo, d = int(m.group(1)), int(m.group(2))
                    dt = datetime(base.year, mo, d)
                    # 若已过期，视为明年
                    if dt < base - timedelta(days=1):
                        dt = datetime(base.year + 1, mo, d)
                    return dt
            except ValueError:
                return None

    # ISO 格式
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[: len(fmt)], fmt)
        except ValueError:
            continue
    return None


def _as_list(value: str | list[str]) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [v for v in value if v]
    if isinstance(value, str):
        # 按常见分隔符拆分
        parts = re.split(r"[,，、/|;；\s]+", value.strip())
        return [p for p in parts if p]
    return []


def normalize_job(raw: RawJob, *, default_category: str = "校招") -> dict:
    """将 RawJob 归一化为可入库的 Job 字典。"""
    text = raw.raw_text or f"{raw.title} {raw.description}"
    company = clean_company(raw.company or _extract_company_from_title(raw.title))

    position = _as_list(raw.position)
    position_details = [d for d in raw.position_details if d.get("name")]
    if not position and position_details:
        position = [d.get("name", "") for d in position_details]
    if not position and raw.title:
        position = [raw.title]

    jtype = normalize_type(raw.type, text)
    if jtype == "其他" and default_category:
        jtype = default_category if default_category in _TYPE_VALUES else "其他"

    locations = _as_list(raw.locations)
    degree = normalize_degree(text, raw.degree)
    majors = _as_list(raw.majors)
    category = classify_category(text, raw.category)

    deadline = parse_date(raw.deadline)
    publish_time = parse_date(raw.publish_time) or datetime.now()

    return {
        "title": raw.title,
        "company": company,
        "position": position,
        "position_details": position_details,
        "type": jtype,
        "category": category,
        "description": raw.description or text,
        "requirements": raw.requirements or [],
        "degree": degree,
        "majors": majors,
        "locations": locations,
        "salary": raw.salary or "",
        "publish_time": publish_time,
        "deadline": deadline,
        "source_id": raw.source_id,
        "source_url": raw.source_url,
        "original_url": raw.original_url,
        "application_url": raw.application_url,
        "source_urls": [raw.original_url] if raw.original_url else [],
        "duplicate_count": 1,
    }


def normalize_event(raw: RawEvent) -> dict:
    """将 RawEvent 归一化为可入库的 Event 字典。"""
    company = clean_company(raw.company or _extract_company_from_title(raw.title))
    start_time = parse_date(raw.start_time)
    end_time = parse_date(raw.end_time, base=start_time) if start_time else parse_date(raw.end_time)

    return {
        "title": raw.title,
        "company": company,
        "event_type": raw.event_type or "宣讲会",
        "start_time": start_time,
        "end_time": end_time,
        "location": raw.location,
        "campus": raw.campus,
        "online": raw.online,
        "registration_url": raw.registration_url,
        "description": raw.description,
        "source_id": raw.source_id,
        "source_url": raw.source_url,
    }


def _extract_company_from_title(title: str) -> str:
    """从标题提取公司名（简单启发式）。"""
    if not title:
        return ""
    known = ["华为", "海力士", "小米", "中兴", "腾讯", "字节跳动", "英伟达", "寒武纪", "阿里巴巴", "百度"]
    for k in known:
        if k in title:
            return k
    # 去掉开场白引号、括号说明和常见招聘后缀，剩余部分作为公司名
    text = title.strip()
    text = re.sub(r"^[“「『].*?[”」』]\s*", "", text)
    text = re.sub(r"[（(].*?[）)]", "", text)
    text = re.sub(
        r"\s*(20\d{2}\s*[-‑~～]\s*20\d{2}届?.*|20\d{2}届.*|20\d{2}年.*|"
        r"校园招聘.*|招聘简章.*|招聘公告.*|秋招.*|春招.*|补招.*|实习招聘.*|招聘.*)$",
        "",
        text,
    )
    return text.strip()
