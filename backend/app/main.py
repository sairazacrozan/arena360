import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routes.auth import router as auth_router
from app.routes.buddy import router as buddy_router
from app.routes.gateflow import router as gateflow_router
from app.routes.health import router as health_router
from app.routes.orders import router as orders_router
from app.routes.tickets import router as tickets_router
from app.routes.transport import router as transport_router
from app.routes.venues import router as venues_router
from app.routes.ws import router as ws_router
from app.services import mongo_service, redis_service
from app.services.async_bridge import clear_main_loop, set_main_loop
from app.services.telemetry_worker import start_telemetry_worker, stop_telemetry_worker
from app.services.ws_manager import ws_manager

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    set_main_loop(asyncio.get_running_loop())
    await redis_service.init_redis()
    await mongo_service.init_mongo()
    await start_telemetry_worker()
    try:
        yield
    finally:
        await stop_telemetry_worker()
        await ws_manager.close_all()
        await mongo_service.close_mongo()
        await redis_service.close_redis()
        clear_main_loop()


app = FastAPI(
    title="ARENA360 API",
    description="Milestone 6 backend for Auth, Digital Tickets, SeatServe, GateFlow, and Intelligent Transportation.",
    version="0.6.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(venues_router)
app.include_router(orders_router)
app.include_router(gateflow_router)
app.include_router(tickets_router)
app.include_router(transport_router)
app.include_router(ws_router)
app.include_router(buddy_router)
