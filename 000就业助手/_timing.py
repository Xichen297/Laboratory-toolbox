import sys, asyncio, time
sys.stdout.reconfigure(encoding='utf-8')
from backend.database.database import init_db, SessionLocal
from backend.services.crawler_service import crawl_all_sources

async def main():
    init_db()
    db = SessionLocal()
    try:
        t0 = time.time()
        results = await crawl_all_sources(db, source_id="dlmu")
        dt = time.time() - t0
        for r in results:
            print(f"  {r['source_id']}: {r['status']} | {r['message']}")
        print(f"\nre-crawl took {dt:.1f}s (should be fast, no LLM)")
    finally:
        db.close()

asyncio.run(main())
