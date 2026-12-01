"""快速冒烟测试：验证 API 各项功能（搜索/筛选/收藏/已读/ICS）。"""
import sys

import httpx

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:6175"


def main() -> None:
    # 搜索
    r = httpx.get(f"{BASE}/api/jobs", params={"search": "华为"}, timeout=30).json()
    print("search 华为:", r["total"], [i["company"] for i in r["items"]])

    # 类型筛选
    r = httpx.get(f"{BASE}/api/jobs", params={"type": "校招"}, timeout=30).json()
    print("type 校招:", r["total"])

    # 高匹配
    r = httpx.get(f"{BASE}/api/jobs", params={"high_match": True}, timeout=30).json()
    print("high_match:", r["total"])

    # 收藏 / 已读
    jid = httpx.get(f"{BASE}/api/jobs", params={"page_size": 1}, timeout=30).json()["items"][0]["id"]
    fav = httpx.post(f"{BASE}/api/jobs/{jid}/favorite", timeout=30).json()
    print("favorite:", fav["is_favorite"])
    read = httpx.post(f"{BASE}/api/jobs/{jid}/read", timeout=30).json()
    print("read:", read["is_read"])

    # 宣讲会 range 筛选
    ev = httpx.get(f"{BASE}/api/events", params={"range": "week"}, timeout=30).json()
    print("events week:", ev["total"])

    # ICS
    eid = httpx.get(f"{BASE}/api/events", timeout=30).json()["items"][0]["id"]
    ics = httpx.get(f"{BASE}/api/events/{eid}/ics", timeout=30)
    print("ics status:", ics.status_code, "| has VEVENT:", "VEVENT" in ics.text)


if __name__ == "__main__":
    main()
