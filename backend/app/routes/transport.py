from fastapi import APIRouter, Depends, Header, Path, Query, Response, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.transport import (
    AdminParkingUpdateRequest,
    AdminShuttleUpdateRequest,
    AdminTransportOverviewResponse,
    CreateShuttleReservationRequest,
    ParkingDetailSchema,
    ParkingPinSchema,
    ParkingPinUpsertRequest,
    ShuttleDetailSchema,
    ShuttleReservationSchema,
    TransportRecommendationsResponse,
    VenueParkingResponse,
    VenueShuttlesResponse,
)
from app.security import (
    AuthenticatedUser,
    get_optional_authenticated_actor,
    require_admin_actor,
    require_authenticated_actor,
    require_demo_simulation_admin,
)
from app.services import transport_service

router = APIRouter(prefix="/api", tags=["transportation"])


@router.get("/venues/{venue_id}/shuttles", response_model=VenueShuttlesResponse)
def get_venue_shuttles(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueShuttlesResponse:
    return transport_service.list_venue_shuttles(db, venue_id)


@router.get("/venues/{venue_id}/parking", response_model=VenueParkingResponse)
def get_venue_parking(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueParkingResponse:
    return transport_service.list_venue_parking(db, venue_id)


@router.get(
    "/venues/{venue_id}/transport-recommendations",
    response_model=TransportRecommendationsResponse,
)
def get_transport_recommendations(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    ticket_id: str | None = Query(default=None, max_length=64),
    require_accessible: bool = Query(default=False),
    actor: AuthenticatedUser | None = Depends(get_optional_authenticated_actor),
    db: Session = Depends(get_db),
) -> TransportRecommendationsResponse:
    return transport_service.get_transport_recommendations(
        db,
        venue_id,
        ticket_id=ticket_id,
        require_accessible=require_accessible,
        actor=actor,
    )


@router.post("/shuttle-reservations", response_model=ShuttleReservationSchema)
def create_shuttle_reservation(
    payload: CreateShuttleReservationRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> ShuttleReservationSchema:
    reservation, created = transport_service.create_shuttle_reservation(
        db, payload, actor, header_idempotency_key=idempotency_key
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return reservation


@router.get("/shuttle-reservations", response_model=list[ShuttleReservationSchema])
def list_shuttle_reservations(
    venue_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> list[ShuttleReservationSchema]:
    return transport_service.list_shuttle_reservations(db, actor, venue_id=venue_id)


@router.get("/shuttle-reservations/{reservation_id}", response_model=ShuttleReservationSchema)
def get_shuttle_reservation(
    reservation_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> ShuttleReservationSchema:
    return transport_service.get_shuttle_reservation(db, reservation_id, actor)


@router.post(
    "/shuttle-reservations/{reservation_id}/cancel",
    response_model=ShuttleReservationSchema,
)
def cancel_shuttle_reservation(
    reservation_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> ShuttleReservationSchema:
    return transport_service.cancel_shuttle_reservation(db, reservation_id, actor)


@router.get(
    "/admin/venues/{venue_id}/transport",
    response_model=AdminTransportOverviewResponse,
)
def get_admin_transport_overview(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_admin_actor),
    db: Session = Depends(get_db),
) -> AdminTransportOverviewResponse:
    return transport_service.get_admin_transport_overview(db, venue_id, actor)


@router.patch("/admin/shuttles/{shuttle_id}", response_model=ShuttleDetailSchema)
def admin_update_shuttle(
    payload: AdminShuttleUpdateRequest,
    shuttle_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_admin_actor),
    db: Session = Depends(get_db),
) -> ShuttleDetailSchema:
    return transport_service.update_admin_shuttle(db, shuttle_id, payload, actor)


@router.patch("/admin/parking/{parking_id}", response_model=ParkingDetailSchema)
def admin_update_parking(
    payload: AdminParkingUpdateRequest,
    parking_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_demo_simulation_admin),
    db: Session = Depends(get_db),
) -> ParkingDetailSchema:
    return transport_service.update_admin_parking(db, parking_id, payload, actor)


@router.get("/venues/{venue_id}/parking-pin", response_model=ParkingPinSchema | None)
def get_my_parking_pin(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> ParkingPinSchema | None:
    return transport_service.get_my_parking_pin(db, venue_id, actor)


@router.put("/venues/{venue_id}/parking-pin", response_model=ParkingPinSchema)
def upsert_my_parking_pin(
    payload: ParkingPinUpsertRequest,
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> ParkingPinSchema:
    return transport_service.upsert_my_parking_pin(db, venue_id, payload, actor)


@router.delete("/venues/{venue_id}/parking-pin")
def delete_my_parking_pin(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> dict[str, bool | str]:
    return transport_service.delete_my_parking_pin(db, venue_id, actor)
