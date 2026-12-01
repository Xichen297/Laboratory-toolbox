"""数据库引擎与会话管理。"""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings

# SQLite 需要 check_same_thread=False 以支持 FastAPI 多线程
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI 依赖：提供数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """创建所有表。"""
    from backend import models  # noqa: F401  确保模型已注册

    Base.metadata.create_all(bind=engine)
    _apply_lightweight_migrations()


def _apply_lightweight_migrations() -> None:
    """为没有 Alembic 的本地项目补齐新增列，旧数据也能继续使用。"""
    if not settings.database_url.startswith("sqlite"):
        return
    inspector = inspect(engine)
    if "jobs" not in inspector.get_table_names():
        return
    columns = {c["name"] for c in inspector.get_columns("jobs")}
    additions = {
        "position_details": "JSON",
        "application_url": "VARCHAR(1024)",
    }
    with engine.begin() as conn:
        for column, column_type in additions.items():
            if column not in columns:
                conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {column} {column_type}"))
        conn.execute(text("UPDATE jobs SET position_details = '[]' WHERE position_details IS NULL"))
        conn.execute(text("UPDATE jobs SET application_url = '' WHERE application_url IS NULL"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_jobs_original_url ON jobs (original_url)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_jobs_source_id ON jobs (source_id)"))
