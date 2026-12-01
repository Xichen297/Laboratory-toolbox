"""
RSS 2.0 XML 生成器

职责：
- 接收 channel 元信息与 item 列表，生成标准 RSS 2.0 XML 字符串
- 只负责"生成 XML"，不涉及日期/数据库查询（那些在 services 层）

生成方式：
- 使用 xml.etree.ElementTree 构造，特殊字符（&、<、> 等）自动转义，天然防 XSS/XML 注入
- 输出带 XML 声明头（encoding="utf-8"），可被标准 RSS 阅读器解析
"""

import xml.etree.ElementTree as ET


def generate_rss(channel, items):
    """
    生成 RSS 2.0 XML 字符串。

    参数：
        channel: dict —— 频道级信息，如
            {"title": ..., "link": ..., "description": ...}
            键名会直接作为 <title>/<link>/<description> 等子元素输出
        items: list[dict] —— 论文条目列表，每个 dict 的键名作为
            <item> 的子元素（如 title/link/description/author/pubDate/guid）

    返回：
        str —— 完整的 RSS XML 文档
    """

    # 根元素：<rss version="2.0">
    rss = ET.Element("rss", {"version": "2.0"})

    # 频道元素：<channel>
    channel_el = ET.SubElement(rss, "channel")

    # 频道级字段
    for key, value in channel.items():
        if value is None:
            continue
        child = ET.SubElement(channel_el, key)
        child.text = str(value)

    # 每条论文生成一个 <item>
    for item in items:
        item_el = ET.SubElement(channel_el, "item")
        for key, value in item.items():
            if value is None:
                continue
            child = ET.SubElement(item_el, key)
            child.text = str(value)

    # 序列化为 XML 文本（带声明头、UTF-8）
    return ET.tostring(rss, encoding="unicode", xml_declaration=True)
