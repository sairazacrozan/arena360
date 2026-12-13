import os
from pathlib import Path
import tempfile
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Ensure unit/API test imports never accidentally target production Neon or external cloud stores
_SAFE_DEFAULT_DB = Path(tempfile.gettempdir()) / "arena360_pytest_default.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_SAFE_DEFAULT_DB.as_posix()}")
os.environ.setdefault("DATABASE_URL_UNPOOLED", f"sqlite:///{_SAFE_DEFAULT_DB.as_posix()}")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("UPSTASH_REDIS_REST_URL", "")
os.environ.setdefault("UPSTASH_REDIS_REST_TOKEN", "")
os.environ.setdefault("MONGODB_URI", "")

from app.database import Base  # noqa: E402
from app.services.buddy_memory_service import reset_buddy_memory_state  # noqa: E402
from app.services.gemini_provider import reset_gemini_provider  # noqa: E402
from app.services.mongo_service import reset_mongo_state  # noqa: E402
from app.services.redis_service import reset_redis_state  # noqa: E402
from seed import seed_database  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_realtime_infra_between_tests():
    reset_redis_state()
    reset_mongo_state()
    reset_buddy_memory_state()
    reset_gemini_provider()
    yield
    reset_redis_state()
    reset_mongo_state()
    reset_buddy_memory_state()
    reset_gemini_provider()


def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture()
def isolated_session_factory(tmp_path):
    db_file = tmp_path / "test_arena360.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False, "timeout": 5},
    )
    event.listen(engine, "connect", enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    try:
        yield TestingSessionLocal, db_url
    finally:
        engine.dispose()


@pytest.fixture()
def seeded_session_factory(isolated_session_factory):
    TestingSessionLocal, db_url = isolated_session_factory
    with TestingSessionLocal() as db:
        seed_database(db, demo_password="TestDemoPass!123")
    return TestingSessionLocal, db_url
