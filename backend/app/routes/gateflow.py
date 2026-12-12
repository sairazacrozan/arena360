from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.gateflow import (
    AdminGateUpdateRequest,
    CongestionAlertDetailSchema,
    GateForecastResponse,
    GateRecommendationRequest,
    GateRecommendationResponse,
    SimulateQueuesRequest,
    SimulateQueuesResponse,
    VenueGateFlowResponse,
)
from app.security import (
    AuthenticatedUser,
    get_optional_authenticated_actor,
    require_admin_actor,
    require_demo_simulation_admin,
)
from app.services import gateflow_service

router = APIRouter(prefix="/api", tags=["gateflow"])


@router.get("/venues/{venue_id}/gateflow", response_model=VenueGateFlowResponse)
def get_venue_gateflow(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    ticket_id: str | None = Query(default=None, max_length=64),
    actor: AuthenticatedUser | None = Depends(get_optional_authenticated_actor),
    db: Session = Depends(get_db),
) -> VenueGateFlowResponse:
    return gateflow_service.get_venue_gateflow(
        db, venue_id, ticket_id=ticket_id, actor=actor
    )


@router.get(
    "/venues/{venue_id}/gates/{gate_id}/forecast",
    response_model=GateForecastResponse,
)
def get_gate_forecast(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    gate_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> GateForecastResponse:
    return gateflow_service.get_gate_forecast(db, venue_id, gate_id)


@router.post(
    "/venues/{venue_id}/gate-recommendations",
    response_model=GateRecommendationResponse,
)
def recommend_gate(
    payload: GateRecommendationRequest,
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser | None = Depends(get_optional_authenticated_actor),
    db: Session = Depends(get_db),
) -> GateRecommendationResponse:
    return gateflow_service.recommend_gate(db, venue_id, payload, actor=actor)


@router.get(
    "/venues/{venue_id}/congestion-alerts",
    response_model=list[CongestionAlertDetailSchema],
)
def get_congestion_alerts(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    include_resolved: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[CongestionAlertDetailSchema]:
    return gateflow_service.list_congestion_alerts(
        db, venue_id, include_resolved=include_resolved
    )


@router.patch("/admin/gates/{gate_id}", response_model=VenueGateFlowResponse)
def admin_update_gate(
    payload: AdminGateUpdateRequest,
    gate_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_admin_actor),
    db: Session = Depends(get_db),
) -> VenueGateFlowResponse:
    return gateflow_service.update_admin_gate(db, gate_id, payload, actor)


@router.post(
    "/admin/venues/{venue_id}/simulate-queues",
    response_model=SimulateQueuesResponse,
)
def admin_simulate_queues(
    payload: SimulateQueuesRequest,
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_demo_simulation_admin),
    db: Session = Depends(get_db),
) -> SimulateQueuesResponse:
    return gateflow_service.simulate_venue_queues(db, venue_id, payload, actor)


@router.post(
    "/admin/congestion-alerts/{alert_id}/acknowledge",
    response_model=CongestionAlertDetailSchema,
)
def admin_acknowledge_alert(
    alert_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_admin_actor),
    db: Session = Depends(get_db),
) -> CongestionAlertDetailSchema:
    return gateflow_service.acknowledge_alert(db, alert_id, actor)
