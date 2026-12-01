# =========================
# 文本归一化
# =========================
# normalize_title: 标题归一化（Unicode/lowercase/去HTML/去URL/去标点/压缩空白/
#                  特殊字符/首尾停用词/保留英文数字 token）
# normalize_author: 作者名归一化（"Zhang, Yong" -> "Yong Zhang"，统一大小写空白）
# =========================

from __future__ import annotations

import html
import re
import unicodedata

# 标题首尾停用词（无信息量的词，归一化后去掉；不放中间词避免破坏语序）
_TITLE_STOPWORDS = {
    "a", "an", "the", "on", "of", "for", "in", "with", "and", "to", "at",
    "from", "by", "via", "toward", "towards",
}

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_NON_WORD_RE = re.compile(r"[^a-z0-9一-鿿]+")  # 保留英文/数字/中文


def strip_arxiv_version(arxiv_id: str) -> str:
    """去掉 arxiv id 的版本后缀：2405.12345v2 -> 2405.12345"""
    return re.sub(r"v\d+$", "", arxiv_id.strip())


def normalize_title(title: str) -> str:
    """
    标题归一化，产出稳定可比较的 normalized title。

    处理顺序:
        1. HTML 反转义 + 去除标签
        2. 去除 URL
        3. Unicode NFKC 归一化
        4. lowercase
        5. 非字母数字字符（标点等）替换为空格
        6. 连续空白压缩
        7. 去除首尾停用词
    注意: 不做"删除冒号后内容"这种粗暴处理，subtitle 会保留参与匹配。
    """
    if not title:
        return ""

    # 1. HTML
    s = _HTML_TAG_RE.sub(" ", title)
    s = html.unescape(s)

    # 2. URL
    s = _URL_RE.sub(" ", s)

    # 3. NFKC + lowercase
    s = unicodedata.normalize("NFKC", s)
    s = s.lower()

    # 5. 非字母数字 -> 空格
    s = _NON_WORD_RE.sub(" ", s)

    # 6. 压缩空白
    tokens = s.split()

    # 7. 去首尾停用词
    while tokens and tokens[0] in _TITLE_STOPWORDS:
        tokens.pop(0)
    while tokens and tokens[-1] in _TITLE_STOPWORDS:
        tokens.pop()

    return " ".join(tokens)


def normalize_author(name: str) -> str:
    """
    作者名归一化，产出规范化字符串（小写、压缩空白）。

    处理:
        "Zhang, Yong"  -> "yong zhang"（姓氏/名字重排）
        "Yong  Zhang"  -> "yong zhang"
        "Y. Zhang"     -> "y zhang"（缩写展开为单 token）
        "Yong Zhang"   -> "yong zhang"
    """
    if not name:
        return ""

    s = unicodedata.normalize("NFKC", name.strip().lower())

    # "Zhang, Yong" -> "yong zhang"
    if "," in s:
        parts = [p.strip() for p in s.split(",") if p.strip()]
        if len(parts) == 2:
            s = f"{parts[1]} {parts[0]}"

    # 压缩空白
    tokens = s.split()

    # 缩写展开: "y." -> "y"（保留首字母，后面比较时作为前缀处理）
    tokens = [t.rstrip(".") for t in tokens]
    return " ".join(tokens)


def author_tokens(name: str) -> list:
    """作者名 -> token 列表（归一化后切分）"""
    return normalize_author(name).split()
