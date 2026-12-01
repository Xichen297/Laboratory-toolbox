"""
RSS 浏览器视图渲染（自包含 HTML 页面）

背景：
    RSS 地址 /rss/feed 默认返回 application/rss+xml 的 XML，
    浏览器直接访问时只会显示一堆 XML 源码，阅读体验差。
    本模块把同一份 channel + items 数据渲染成美观的 HTML 页面，
    供浏览器访问时展示（RSS 阅读器仍拿到标准 XML，不受影响）。

页面功能：
    - 顶部：频道标题 + 订阅地址（可一键复制）
    - 左侧：Categories 分类栏（按论文 keyword 聚合，点击筛选，类似搜索引擎侧栏）
    - 右侧：论文条目列表，标题跳转站内论文详情页（/paper/<id>）

安全：
    所有来自数据库的文本（标题/作者/摘要/日期/分类）一律 html.escape 转义，
    防止任何文本被当作 HTML 解析（防 XSS）。
"""

import html

# 页面标题（与 rss_service.RSS_TITLE 含义一致，仅用于展示）
_PAGE_TITLE = "每日论文 RSS 订阅"

# 内联 CSS：浅灰底 + 深蓝主色，左侧分类栏 + 右侧条目列表
_CSS = """
* { box-sizing: border-box; }
body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
    background: #f0f2f5;
    color: #222;
}
.hero {
    background: linear-gradient(135deg, #003b71, #0066a1);
    color: #fff;
    padding: 32px 20px 24px;
    text-align: center;
}
.hero h1 { margin: 0 0 8px; font-size: 1.5rem; }
.hero p { margin: 0 auto 16px; max-width: 640px; opacity: 0.85; font-size: 0.95rem; }
.feed-url {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    max-width: 90vw;
    background: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 999px;
    padding: 8px 8px 8px 18px;
}
.feed-url code { color: #fff; font-size: 0.85rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.feed-url button {
    flex-shrink: 0;
    border: none;
    border-radius: 999px;
    background: #fff;
    color: #003b71;
    font-size: 0.85rem;
    font-weight: 600;
    padding: 7px 16px;
    cursor: pointer;
}
.feed-url button:hover { opacity: 0.9; }
.hint { margin: 14px auto 0; max-width: 640px; font-size: 0.82rem; opacity: 0.7; }
.layout {
    display: flex;
    gap: 20px;
    max-width: 1080px;
    margin: 24px auto 60px;
    padding: 0 16px;
    align-items: flex-start;
}
.sidebar {
    flex: 0 0 200px;
    position: sticky;
    top: 20px;
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.07);
    padding: 16px 12px;
}
.sidebar h3 { margin: 0 0 12px; font-size: 0.95rem; color: #374151; }
.sidebar ul { list-style: none; margin: 0; padding: 0; }
.sidebar li {
    padding: 8px 10px;
    border-radius: 8px;
    font-size: 0.88rem;
    color: #4b5563;
    cursor: pointer;
    display: flex;
    justify-content: space-between;
    gap: 8px;
    transition: background 0.15s, color 0.15s;
}
.sidebar li:hover { background: #eef2f7; }
.sidebar li.active { background: #003b71; color: #fff; }
.sidebar li .count { opacity: 0.6; font-size: 0.8rem; }
.sidebar li.active .count { opacity: 0.8; }
.content { flex: 1; min-width: 0; }
.item {
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.07);
    padding: 18px 22px;
    margin-bottom: 14px;
}
.item h2 { margin: 0 0 8px; font-size: 1.05rem; line-height: 1.45; }
.item h2 a { color: #003b71; text-decoration: none; }
.item h2 a:hover { text-decoration: underline; }
.meta { font-size: 0.82rem; color: #6b7280; margin-bottom: 10px; }
.abstract { font-size: 0.9rem; line-height: 1.65; color: #374151; margin: 0; }
.tag {
    display: inline-block;
    font-size: 0.75rem;
    color: #0066a1;
    background: #e8f1f8;
    border-radius: 999px;
    padding: 2px 10px;
    margin-right: 8px;
}
.item.hidden { display: none; }
.rec-banner {
    background: #fff7e8;
    border: 1px solid #f0d9a8;
    color: #8a6d1f;
    border-radius: 12px;
    padding: 12px 18px;
    margin-bottom: 16px;
    font-size: 0.9rem;
}
.rec-tag {
    display: inline-block;
    font-size: 0.72rem;
    color: #8a5a00;
    background: #ffefd0;
    border-radius: 999px;
    padding: 1px 9px;
    margin-right: 8px;
    vertical-align: 1px;
}
.empty, .empty-cat {
    text-align: center;
    color: #6b7280;
    padding: 48px 0;
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.07);
}
.empty p, .empty-cat p { font-size: 0.95rem; margin: 6px 0; }
.empty-cat { display: none; }
footer { text-align: center; color: #9ca3af; font-size: 0.8rem; padding: 0 0 40px; }
@media (max-width: 720px) {
    .layout { flex-direction: column; }
    .sidebar { position: static; flex-basis: auto; width: 100%; }
    .sidebar ul { display: flex; flex-wrap: wrap; gap: 4px; }
    .sidebar li { flex: none; }
}
"""


def _escape(value):
    """对任意字段做 HTML 转义，None 转空串。"""
    return html.escape(str(value or ""), quote=True)


def render_rss_html(channel, items, feed_url, recommended=False):
    """把 RSS channel + items 渲染成完整 HTML 页面字符串。

    参数：
        channel:    dict（title / link / description，来自 rss_service.build_channel）
        items:      list[dict]（RSS item 数据，来自 rss_service.build_items，
                    含 local_url 站内地址与 keyword 分类；
                    推荐模式下为 rss_service.get_recommendations 的输出）
        feed_url:   RSS 地址（浏览器地址栏展示 + 复制用）
        recommended: 是否推荐模式（今天无更新论文，items 为按领域随机推荐）

    返回：
        str —— 完整 HTML 文档
    """
    channel_title = _escape(channel.get("title", "RSS Feed"))
    channel_desc = _escape(channel.get("description", ""))
    feed_url_esc = _escape(feed_url)

    # 按 keyword 聚合分类及计数（保持首次出现的顺序，与左侧栏展示一致）
    cat_count = {}
    for it in items:
        cat = it.get("keyword") or "未分类"
        cat_count[cat] = cat_count.get(cat, 0) + 1

    # 左侧分类栏（"全部" + 各分类，数据量不足 2 个分类时不显示侧栏）
    total = len(items)
    if len(cat_count) >= 2:
        sidebar_li = [f'<li data-cat="__all__" class="active">全部<span class="count">{total}</span></li>']
        for cat, cnt in cat_count.items():
            cat_esc = _escape(cat)
            sidebar_li.append(
                f'<li data-cat="{cat_esc}">{cat_esc}<span class="count">{cnt}</span></li>'
            )
        sidebar_html = (
            '<aside class="sidebar"><h3>Categories</h3><ul>'
            + "".join(sidebar_li)
            + "</ul></aside>"
        )
    else:
        sidebar_html = ""

    # 条目卡片（站内链接优先，点击进入本地论文详情页；推荐条目带"推荐"徽标）
    item_html_parts = []
    for it in items:
        title = _escape(it.get("title"))
        link = _escape(it.get("local_url") or it.get("link"))
        author = _escape(it.get("author"))
        pub_date = _escape(it.get("pubDate"))
        abstract = _escape(it.get("description"))
        cat = _escape(it.get("keyword") or "未分类")
        is_rec = bool(it.get("recommended"))

        # 日期只保留 "2026-08-24" 部分，RFC 822 长格式太占行
        pub_date_short = pub_date.split(" ")[0] if pub_date else ""

        meta_parts = []
        if pub_date_short:
            meta_parts.append(pub_date_short)
        if author:
            meta_parts.append(author)
        meta = " · ".join(meta_parts)

        rec_tag = '<span class="rec-tag">推荐</span>' if is_rec else ""
        title_html = f'<a href="{link}" target="_blank" rel="noopener noreferrer">{title}</a>' if link else title
        item_html_parts.append(
            f'<div class="item" data-cat="{cat}">'
            f'<h2>{rec_tag}{title_html}</h2>'
            f'<div class="meta"><span class="tag">{cat}</span>{meta}</div>'
            f'<p class="abstract">{abstract}</p>'
            f"</div>"
        )
    items_html = "\n".join(item_html_parts)

    # 推荐模式：顶部提示"今天无更新，以下为各领域推荐"；正常模式空态提示
    banner_html = ""
    if recommended:
        banner_html = (
            '<div class="rec-banner">今天还没有在 arXiv 上更新的论文，'
            "为你随机推荐各领域的最新文献（刷新页面可换一批）</div>"
        )
    elif not items_html:
        items_html = (
            '<div class="empty"><p>今天还没有在 arXiv 上更新的论文</p>'
            "<p>论文更新后，这里会自动列出当天所有更新的论文</p></div>"
        )

    # 订阅提示
    hint_html = "订阅方法：复制上方地址，粘贴到任意 RSS 阅读器（如 Feedly、Inoreader、FreshRSS）即可订阅每日论文"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{channel_title}</title>
<style>{_CSS}</style>
</head>
<body>
<div class="hero">
    <h1>{channel_title}</h1>
    <p>{channel_desc}</p>
    <div class="feed-url">
        <code id="feedUrl">{feed_url_esc}</code>
        <button onclick="copyFeedUrl()">复制地址</button>
    </div>
    <div class="hint">{hint_html}</div>
</div>
<div class="layout">
    {sidebar_html}
    <main class="content" id="content">
        {banner_html}
        {items_html}
        <div class="empty-cat" id="emptyCat"><p>该分类下暂无论文</p></div>
    </main>
</div>
<footer>Daily Paper Update · 每日论文 RSS 订阅</footer>
<script>
function copyFeedUrl() {{
    var url = document.getElementById('feedUrl');
    navigator.clipboard.writeText(url.textContent).then(function () {{
        var btn = event.target;
        var old = btn.textContent;
        btn.textContent = '已复制 ✓';
        setTimeout(function () {{ btn.textContent = old; }}, 1200);
    }});
}}
// 左侧分类筛选：点击分类 → 只显示该分类条目
var catItems = document.querySelectorAll('.item');
var sidebar = document.querySelector('.sidebar');
if (sidebar) {{
    sidebar.querySelectorAll('li').forEach(function (li) {{
        li.addEventListener('click', function () {{
            sidebar.querySelectorAll('li').forEach(function (x) {{ x.classList.remove('active'); }});
            li.classList.add('active');
            var target = li.getAttribute('data-cat');
            var shown = 0;
            catItems.forEach(function (item) {{
                var match = target === '__all__' || item.getAttribute('data-cat') === target;
                item.classList.toggle('hidden', !match);
                if (match) shown++;
            }});
            document.getElementById('emptyCat').style.display = shown === 0 && catItems.length > 0 ? 'block' : 'none';
        }});
    }});
}}
</script>
</body>
</html>
"""
