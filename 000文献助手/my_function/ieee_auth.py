# -*- coding: utf-8 -*-
"""IEEE Xplore 登录态辅助模块.

支持两种 Cookie 来源（放在本文件同目录的 ieee_cookies.txt）:
1. 浏览器 F12 复制的原始头: "JSESSIONID=xxx; ipaToken=xxx"
2. Netscape cookies.txt 格式（EditThisCookie / cookie-editor 导出）
"""
import os
import re
import time
import requests
from http.cookiejar import MozillaCookieJar

_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIE_FILE = os.path.join(_DIR, "ieee_cookies.txt")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")


def load_ieee_cookies(session, cookie_file=None):
    """从 ieee_cookies.txt 读取登录 Cookie 并注入 session."""
    cookie_file = cookie_file or COOKIE_FILE
    if not os.path.exists(cookie_file):
        return 0
    raw = open(cookie_file, encoding="utf-8").read().strip()
    if not raw:
        return 0

    # Netscape cookies.txt 格式
    if "\t" in raw[:2000]:
        jar = MozillaCookieJar()
        try:
            jar.load(cookie_file, ignore_discard=True, ignore_expires=True)
            n = 0
            for c in jar:
                session.cookies.set_cookie(c)
                n += 1
            print(f"    已加载 Netscape Cookie ({n} 项)")
            return n
        except Exception as e:
            print(f"!! Cookie 文件解析失败: {e}")
            return 0

    # 浏览器复制的原始头格式: "name=value; name2=value2"
    count = 0
    for line in raw.splitlines():
        line = line.strip()
        if line.lower().startswith("cookie:"):
            line = line[7:].strip()
        for pair in line.split(";"):
            pair = pair.strip()
            if not pair or "=" not in pair:
                continue
            name, _, value = pair.partition("=")
            session.cookies.set(name.strip(), value.strip())
            count += 1
    print(f"    已加载登录 Cookie ({count} 项)")
    return count


def make_download_session():
    session = requests.Session()
    load_ieee_cookies(session)
    session.headers.update({
        "User-Agent": UA,
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://ieeexplore.ieee.org/",
    })
    return session


def _looks_like_pdf(resp):
    ctype = resp.headers.get("Content-Type", "").lower()
    if "application/pdf" in ctype:
        return True
    return resp.content[:5] == b"%PDF-"


def _extract_pdf_link(html):
    """从 stamp.jsp 页面里提取真正的 PDF 地址（iframe src）."""
    m = re.search(r'<iframe[^>]+src="([^"]+\.pdf[^"]*)"', html)
    if m:
        return m.group(1).replace("&amp;", "&")
    m = re.search(r'(https://ieeexplore\.ieee\.org/ielx?\d+/[^"\' ]+\.pdf)', html)
    if m:
        return m.group(1)
    return None


def _extract_metadata(html):
    """从详情页 HTML 提取内嵌 metadata JSON（含 pdfPath / isOpenAccess）."""
    import json as _json
    m = re.search(r'xplGlobal\.document\.metadata\s*=\s*(\{.*?\});\s*\n', html, re.S)
    if not m:
        m = re.search(r'xplGlobal\.document\.metadata\s*=\s*(\{.*?\})\s*;', html, re.S)
    if m:
        try:
            return _json.loads(m.group(1))
        except Exception:
            pass
    # 宽松兜底：单独抓 pdfPath
    m = re.search(r'"pdfPath"\s*:\s*"([^"]+)"', html)
    if m:
        return {"pdfPath": m.group(1)}
    return None


def download_pdf(paper, save_path, max_retries=3):
    """下载单篇 PDF.

    路由顺序:
      1. 详情页 HTML -> 内嵌 metadata 的 pdfPath（/iel8/... 真实地址）
      2. 旧版 getPDF.jsp / stamp.jsp 兜底
    校外网络下载订阅内容会得到 ?denied= 重定向（机构权限与 IP 绑定），
    此时提示需要校园网/学校 VPN，或使用 --oa-only 模式。
    """
    if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
        return True

    ieee_id = paper["ieee_id"]
    session = make_download_session()
    doc_url = f"https://ieeexplore.ieee.org/document/{ieee_id}/"

    for attempt in range(max_retries):
        try:
            print(f"    下载 PDF ({attempt + 1}/{max_retries})...")

            # ---- 路由 1: 详情页 -> pdfPath 直取 ----
            resp = session.get(doc_url, timeout=60, allow_redirects=True)
            final_url = resp.url or ""
            if "?denied=" in final_url or "denied=" in final_url:
                print("    !! 无下载权限: 机构认证与 IP 绑定，校外需连学校 VPN，"
                      "或用 --oa-only 只抓开放获取论文")
                return False
            if _looks_like_pdf(resp) and len(resp.content) > 10000:
                with open(save_path, "wb") as f:
                    f.write(resp.content)
                print("    OK PDF 下载成功 (direct)")
                return True

            meta = _extract_metadata(resp.text)
            pdf_path = (meta or {}).get("pdfPath")
            if pdf_path:
                if pdf_path.startswith("/"):
                    pdf_url = "https://ieeexplore.ieee.org" + pdf_path
                elif pdf_path.startswith("http"):
                    pdf_url = pdf_path
                else:
                    pdf_url = "https://ieeexplore.ieee.org/" + pdf_path
                resp2 = session.get(pdf_url, headers={
                    "Referer": doc_url,
                    "Accept": "application/pdf,*/*",
                }, timeout=60, allow_redirects=True)
                if _looks_like_pdf(resp2) and len(resp2.content) > 10000:
                    with open(save_path, "wb") as f:
                        f.write(resp2.content)
                    print("    OK PDF 下载成功 (pdfPath)")
                    return True
                if "?denied=" in (resp2.url or ""):
                    print("    !! 无下载权限: 机构认证与 IP 绑定，校外需连学校 VPN，"
                          "或用 --oa-only 只抓开放获取论文")
                    return False

            # ---- 路由 2: 旧接口兜底 ----
            direct_pdf = (f"https://ieeexplore.ieee.org/stampPDF/getPDF.jsp"
                          f"?tp=&arnumber={ieee_id}&ref=")
            resp3 = session.get(direct_pdf, timeout=60, allow_redirects=True)
            if _looks_like_pdf(resp3) and len(resp3.content) > 10000:
                with open(save_path, "wb") as f:
                    f.write(resp3.content)
                print("    OK PDF 下载成功 (getPDF)")
                return True

            stamp_url = (f"https://ieeexplore.ieee.org/stamp/stamp.jsp"
                         f"?tp=&arnumber={ieee_id}")
            resp4 = session.get(stamp_url, headers={
                "Accept": "text/html,application/xhtml+xml,*/*",
            }, timeout=60, allow_redirects=True)
            if _looks_like_pdf(resp4) and len(resp4.content) > 10000:
                with open(save_path, "wb") as f:
                    f.write(resp4.content)
                print("    OK PDF 下载成功 (stamp)")
                return True
            if "?denied=" in (resp4.url or ""):
                print("    !! 无下载权限: 机构认证与 IP 绑定，校外需连学校 VPN，"
                      "或用 --oa-only 只抓开放获取论文")
                return False

            html = resp4.text
            low = html.lower()
            if "institutional sign in" in low or "sign in to continue" in low \
                    or "verify you are human" in low[:3000]:
                print("    !! 未授权: 需要校园网 IP 或有效登录 Cookie")
                return False

            pdf_link = _extract_pdf_link(html) or pdf_path
            if pdf_link:
                if pdf_link.startswith("/"):
                    pdf_link = "https://ieeexplore.ieee.org" + pdf_link
                resp5 = session.get(pdf_link, headers={
                    "Referer": stamp_url,
                    "Accept": "application/pdf,*/*",
                }, timeout=60, allow_redirects=True)
                if _looks_like_pdf(resp5) and len(resp5.content) > 10000:
                    with open(save_path, "wb") as f:
                        f.write(resp5.content)
                    print("    OK PDF 下载成功")
                    return True

            print("    !! 未能取得 PDF（权限不足或登录态失效）")
        except Exception as e:
            print(f"    XX 下载失败: {e}")
        time.sleep(3 * (attempt + 1))
    return False
