"""pytest 配置：设置项目路径与测试数据库。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 项目根目录加入 sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# 在导入 backend 之前设置测试数据库与禁用调度器
_TEST_DB = ROOT / "data" / "test_jobradar.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["JOBRADAR_DISABLE_SCHEDULER"] = "1"
os.environ["JOBRADAR_TEST_MODE"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database.database import Base, engine  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _init_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    from backend.database.database import SessionLocal

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
