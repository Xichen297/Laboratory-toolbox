"""URL 去重：规范化 URL 以识别同一链接。"""
from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

# 常见的跟踪/无关参数
_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "spm", "from", "source", "ref", "refer", "share_token", "share_source",
    "timestamp", "ts", "random", "nonce", "_", "t", "signature", "sign",
}


def canonical_url(url: str) -> str:
    """生成规范化 URL：
    - 去除协议大小写、默认端口
    - 去除 fragment
    - 去除跟踪参数
    - 参数排序
    """
    if not url:
        return ""
    try:
        parts = urlparse(url.strip())
    except ValueError:
        return url.strip()

    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    # 去除默认端口
    if (scheme == "http" and netloc.endswith(":80")) or (scheme == "https" and netloc.endswith(":443")):
        netloc = netloc.rsplit(":", 1)[0]

    path = parts.path or "/"
    # 去除末尾斜杠（根路径除外）
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    # 过滤跟踪参数并排序
    query_items = parse_qsl(parts.query, keep_blank_values=True)
    filtered = [(k, v) for k, v in query_items if k.lower() not in _TRACKING_PARAMS]
    filtered.sort(key=lambda x: x[0])
    query = urlencode(filtered)

    return urlunparse((scheme, netloc, path, "", query, ""))


def urls_equivalent(url_a: str, url_b: str) -> bool:
    return canonical_url(url_a) == canonical_url(url_b)
