from pathlib import Path
from dotenv import dotenv_values
import pytest
from sqlalchemy import create_engine, text
from app.config import normalize_psycopg_url

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.mark.integration
def test_neon_readonly_connectivity():
    """Read-only Neon PostgreSQL connectivity check with bounded 5s timeout."""
    env_map = dotenv_values(BACKEND_DIR / ".env")
    urls = [
        normalize_psycopg_url(val)
        for key in (
            "DATABASE_URL",
            "DATABASE_URL_UNPOOLED",
            "DEV_DATABASE_URL",
            "DEV_DATABASE_URL_UNPOOLED",
        )
        if (val := env_map.get(key))
    ]
    assert len(urls) == 4, "Expected all four Neon URLs in backend/.env"

    for url in urls:
        eng = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
        try:
            with eng.connect() as conn:
                assert conn.execute(text("SELECT 1")).scalar_one() == 1
        finally:
            eng.dispose()
