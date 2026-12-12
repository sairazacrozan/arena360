from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routes.health import router as health_router
from app.routes.venues import router as venues_router

settings = get_settings()

app = FastAPI(
    title="ARENA360 API",
    description="Milestone 2 backend foundation for SeatServe and GateFlow.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(venues_router)
