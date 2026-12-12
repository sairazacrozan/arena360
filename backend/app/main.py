from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routes.auth import router as auth_router
from app.routes.gateflow import router as gateflow_router
from app.routes.health import router as health_router
from app.routes.orders import router as orders_router
from app.routes.tickets import router as tickets_router
from app.routes.transport import router as transport_router
from app.routes.venues import router as venues_router
from app.services.telemetry_worker import start_telemetry_worker, stop_telemetry_worker

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await start_telemetry_worker()
    try:
        yield
    finally:
        await stop_telemetry_worker()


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
