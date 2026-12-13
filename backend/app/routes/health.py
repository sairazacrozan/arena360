import asyncio
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.services import mongo_service, redis_service
from app.services.telemetry_worker import is_worker_running
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["health"])


async def _collect_infrastructure_health(db: Session) -> dict:
    settings = get_settings()

    def _check_pg() -> str:
        try:
            db.execute(text("SELECT 1"))
            return "connected"
        except SQLAlchemyError:
            return "unavailable"

    db_status = await asyncio.to_thread(_check_pg)
    redis_health, mongo_health = await asyncio.gather(
        redis_service.ping_health(),
        mongo_service.ping_health(),
    )
    ws_health = ws_manager.get_status()
    worker_running = is_worker_running()
    worker_health = {
        "status": "running" if worker_running else (
            "stopped" if settings.enable_background_telemetry_sim else "disabled"
        ),
        "interval_seconds": settings.gateflow_sim_interval_seconds,
        "enabled": settings.enable_background_telemetry_sim,
    }

    overall_status = "ok" if db_status == "connected" else "degraded"
    return {
        "status": overall_status,
        "database": db_status,
        "environment": settings.environment,
        "is_demo": True,
        "services": {
            "postgresql": {"status": db_status},
            "redis": redis_health,
            "mongodb": mongo_health,
            "websocket_manager": ws_health,
            "telemetry_worker": worker_health,
        },
    }


@router.get("/health")
async def health_check(db: Session = Depends(get_db)) -> dict:
    return await _collect_infrastructure_health(db)


@router.get("/api/health")
async def api_health_check(db: Session = Depends(get_db)) -> dict:
    return await _collect_infrastructure_health(db)
