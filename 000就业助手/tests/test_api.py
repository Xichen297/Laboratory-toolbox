"""测试 API 与数据库写入。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.database import repository
from backend.database.database import SessionLocal


class TestApi:
    def test_health(self, client: TestClient):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_crawl_creates_data(self, client: TestClient):
        r = client.post("/api/crawl")
        assert r.status_code == 200
        results = r.json()["results"]
        assert len(results) >= 1
        assert results[0]["new_count"] > 0

        # 数据写入数据库
        stats = client.get("/api/stats").json()
        assert stats["total_jobs"] > 0
        assert stats["total_events"] > 0

    def test_crawl_dedup(self, client: TestClient):
        client.post("/api/crawl")
        r = client.post("/api/crawl")
        results = r.json()["results"]
        # 第二次抓取应为 0 新增
        assert all(res["new_count"] == 0 for res in results)

    def test_jobs_list_and_filter(self, client: TestClient):
        client.post("/api/crawl")
        r = client.get("/api/jobs", params={"page_size": 5})
        assert r.status_code == 200
        data = r.json()
        assert data["total"] > 0
        assert len(data["items"]) <= 5

        # 类型筛选
        r2 = client.get("/api/jobs", params={"type": "校招"})
        assert r2.status_code == 200
        for item in r2.json()["items"]:
            assert item["type"] == "校招"

    def test_favorite_and_read(self, client: TestClient):
        client.post("/api/crawl")
        job_id = client.get("/api/jobs", params={"page_size": 1}).json()["items"][0]["id"]

        r = client.post(f"/api/jobs/{job_id}/favorite")
        assert r.status_code == 200
        assert r.json()["is_favorite"] is True

        r = client.post(f"/api/jobs/{job_id}/read")
        assert r.status_code == 200
        assert r.json()["is_read"] is True

    def test_events_and_ics(self, client: TestClient):
        client.post("/api/crawl")
        r = client.get("/api/events")
        assert r.status_code == 200
        events = r.json()["items"]
        assert len(events) > 0

        ics = client.get(f"/api/events/{events[0]['id']}/ics")
        assert ics.status_code == 200
        assert "BEGIN:VEVENT" in ics.text

    def test_profile_crud(self, client: TestClient):
        r = client.get("/api/settings/profile")
        assert r.status_code == 200

        update = {
            "degree": ["硕士"],
            "majors": ["通信"],
            "target_companies": ["华为"],
            "target_positions": ["算法"],
            "locations": ["深圳"],
        }
        r = client.put("/api/settings/profile", json=update)
        assert r.status_code == 200
        assert r.json()["target_companies"] == ["华为"]


class TestRepositoryWrite:
    def test_create_and_merge_job(self, db_session):
        data = {
            "title": "测试岗位",
            "company": "测试公司",
            "position": ["工程师"],
            "type": "校招",
            "category": ["算法"],
            "content_hash": "unique_hash_001",
            "original_url": "https://example.com/a",
            "source_urls": ["https://example.com/a"],
        }
        job = repository.create_job(db_session, data)
        assert job.id is not None

        # 合并来源
        repository.merge_job_source(db_session, job, "https://example.com/b")
        assert len(job.source_urls) == 2
        assert job.duplicate_count == 2
