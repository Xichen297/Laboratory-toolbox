"""
RSS 路由层（Flask Blueprint）

提供两个接口：
- GET /rss/feed        —— 当天论文的 RSS 2.0 XML（供 RSS 阅读器/浏览器直接访问）
- GET /api/rss/info    —— RSS 订阅信息 JSON（供前端弹窗展示）

注册方式：在 Back-end.py 中
    from backend.routes.rss import rss_bp
    app.register_blueprint(rss_bp)
"""

from flask import Blueprint, Response, jsonify, request

from backend.services import rss_service
from backend.utils.rss_generator import generate_rss
from backend.utils.rss_html_view import render_rss_html

rss_bp = Blueprint("rss", __name__)


def _is_browser_request():
    """判断请求是否来自浏览器（页面导航），而非 RSS 阅读器。

    浏览器导航请求的 Accept 头会声明 text/html 且不偏好 rss+xml；
    RSS 阅读器会显式声明 application/rss+xml。
    best_match 按 Accept 中声明的优先级挑选，*/* 时选第一个候选（rss+xml）。
    """
    best = request.accept_mimetypes.best_match(["application/rss+xml", "text/html"])
    return best == "text/html"


def _frontend_base():
    """推导前端站点的地址（论文条目跳转站内详情页用）。

    优先取请求的 Origin / Referer（浏览器访问时能拿到前端地址，
    可适配 5173/5174 等不同 dev 端口），都没有时退回默认 http://localhost:5173。
    """
    origin = request.headers.get("Origin")
    if origin:
        return origin.rstrip("/")
    referer = request.headers.get("Referer")
    if referer:
        return referer.rstrip("/")
    return "http://localhost:5173"


@rss_bp.route("/rss/feed")
def rss_feed():
    """返回当天在 arXiv 上更新过的论文（updated 为今天）的 RSS 2.0 XML，
    或供浏览器直接阅读的 HTML 页面。

    本接口始终返回当天最新数据（不做缓存）。

    浏览器直接访问时返回渲染好的 HTML 页面（rss_html_view），
    RSS 阅读器订阅仍返回标准 XML；可用 ?format=xml 强制返回 XML。
    """
    # 查询当天更新的论文
    today_str, papers = rss_service.get_today_papers()

    # 组装 RSS 内容
    # 频道链接用当前请求的根地址，保证阅读器订阅后能访问回系统
    base_url = request.host_url.rstrip("/")
    channel = rss_service.build_channel(base_url)
    # 条目链接指向站内论文详情页（前端 /paper/<id>），地址从请求头推导
    items = rss_service.build_items(papers, site_base=_frontend_base())

    # 浏览器导航 → 渲染好的 HTML 阅读页；阅读器/curl/强制参数 → 标准 XML
    if request.args.get("format") != "xml" and _is_browser_request():
        # 今天没有更新的论文时，按领域随机推荐一些论文，避免页面空白
        recommended = not items
        if recommended:
            items = rss_service.get_recommendations(site_base=_frontend_base())
        html = render_rss_html(channel, items, f"{base_url}/rss/feed", recommended=recommended)
        return Response(
            html,
            mimetype="text/html",
            headers={"Cache-Control": "no-cache"},
        )

    xml = generate_rss(channel, items)

    # 标准 RSS Content-Type
    return Response(
        xml,
        mimetype="application/rss+xml",
        headers={"Cache-Control": "no-cache"},
    )


@rss_bp.route("/api/rss/info")
def rss_info():
    """返回 RSS 订阅信息（前端弹窗展示用）。

    返回结构：
    {
        "status": "success",
        "rss_url": "http://<host>/rss/feed",   # 完整订阅地址（动态生成，不写死）
        "rss_path": "/rss/feed",               # 相对路径
        "title": "Daily Paper Update",
        "description": "Daily newly crawled papers",
        "last_update": "2026-08-24"            # 当天日期
    }
    """
    base_url = request.host_url.rstrip("/")
    info = rss_service.get_rss_info(base_url)
    info["status"] = "success"
    return jsonify(info)
