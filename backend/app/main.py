from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routes.gateflow import router as gateflow_router
from app.routes.health import router as health_router
from app.routes.orders import router as orders_router
from app.routes.venues import router as venues_router

settings = get_settings()

app = FastAPI(
    title="ARENA360 API",
    description="Milestone 4 backend for SeatServe food delivery and GateFlow queue redistribution.",
    version="0.4.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(venues_router)
app.include_router(orders_router)
app.include_router(gateflow_router)
