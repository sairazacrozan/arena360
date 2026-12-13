"""Milestone 6: Intelligent Shuttle Reservations, Smart Parking, and GateFlow-aware Transport Recommendations."""
from datetime import datetime, timedelta, timezone
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import (
    EntranceGate,
    ParkingLocation,
    ParkingPin,
    Shuttle,
    ShuttleReservation,
    Ticket,
    User,
    Venue,
)
from app.schemas.gateflow import GateRecommendationRequest
from app.schemas.transport import (
    AdminParkingUpdateRequest,
    AdminShuttleUpdateRequest,
    AdminTransportOverviewResponse,
    CreateShuttleReservationRequest,
    ParkingDetailSchema,
    ParkingPinSchema,
    ParkingPinUpsertRequest,
    ParkingScoreBreakdownSchema,
    RecommendedParkingOptionSchema,
    RecommendedShuttleOptionSchema,
    ShuttleDetailSchema,
    ShuttleReservationSchema,
    ShuttleScoreBreakdownSchema,
    TransportRecommendationsResponse,
    VenueParkingResponse,
    VenueShuttlesResponse,
)
from app.security import AuthenticatedUser
from app.services import gateflow_service, realtime_service, ticket_service

IST = timezone(timedelta(hours=5, minutes=30))

SHUTTLE_WEIGHTS = {
    "travel_duration_mins": 0.40,
    "gate_alignment_and_congestion": 0.30,
    "departure_wait_factor": 0.15,
    "seat_pressure_factor": 0.15,
}

PARKING_WEIGHTS = {
    "walking_time_mins": 0.45,
    "gate_alignment_and_congestion": 0.30,
    "occupancy_pressure_factor": 0.25,
}

PARKING_OCCUPANCY_NOTICE = (
    "Simulated parking occupancy (demo records). Parking spaces are informational only and cannot be reserved."
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_ist(dt: datetime | None, fallback: str = "") -> str:
    if dt is None:
        return fallback
    return f"{_as_utc(dt).astimezone(IST).strftime('%d %b · %H:%M')} IST"


def _emit_shuttle_availability(shuttle_schema: ShuttleDetailSchema, source: str = "transport") -> None:
    realtime_service.sync_emit_event(
        event_type="shuttle.availability_changed",
        venue_id=shuttle_schema.venue_id,
        entity_id=shuttle_schema.id,
        entity_type="shuttle",
        source=source,
        invalidate_caches=True,
        ws_payload={
            "shuttle_id": shuttle_schema.id,
            "venue_id": shuttle_schema.venue_id,
            "route_name": shuttle_schema.route_name,
            "seats_remaining": shuttle_schema.seats_remaining,
            "capacity": shuttle_schema.capacity,
            "status": shuttle_schema.status,
            "is_bookable": shuttle_schema.is_bookable,
        },
    )


def _emit_reservation_event(
    event_type: str,
    res_schema: ShuttleReservationSchema,
    user_id: str,
) -> None:
    realtime_service.sync_emit_event(
        event_type=event_type,
        venue_id=res_schema.venue_id,
        entity_id=res_schema.id,
        entity_type="reservation",
        source="transport",
        target_user_id=user_id,
        ws_payload={
            "reservation_id": res_schema.id,
            "reservation_reference": res_schema.reservation_reference,
            "venue_id": res_schema.venue_id,
            "shuttle_id": res_schema.shuttle_id,
            "route_name": res_schema.route_name,
            "seats_reserved": res_schema.seats_reserved,
            "status": res_schema.status,
        },
    )


def _emit_parking_occupancy(parking_schema: ParkingDetailSchema) -> None:
    realtime_service.sync_emit_event(
        event_type="parking.occupancy_changed",
        venue_id=parking_schema.venue_id,
        entity_id=parking_schema.id,
        entity_type="parking",
        source="transport_admin",
        invalidate_caches=True,
        ws_payload={
            "parking_id": parking_schema.id,
            "venue_id": parking_schema.venue_id,
            "zone_name": parking_schema.zone_name,
            "occupied_spaces": parking_schema.occupied_spaces,
            "available_spaces": parking_schema.available_spaces,
            "total_spaces": parking_schema.total_spaces,
            "occupancy_percent": parking_schema.occupancy_percent,
            "operating_status": parking_schema.operating_status,
        },
    )


def _get_venue_or_404(db: Session, venue_id: str) -> Venue:
    venue = db.scalar(select(Venue).where(Venue.id == venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{venue_id}' was not found.",
        )
    return venue


def _evaluate_visitor_venue_pass(
    db: Session,
    user_id: str,
    venue: Venue,
    now_utc: datetime,
) -> tuple[bool, str | None]:
    tickets = list(
        db.scalars(
            select(Ticket)
            .where(Ticket.user_id == user_id, Ticket.venue_id == venue.id)
            .order_by(Ticket.created_at.desc(), Ticket.id.asc())
        )
    )
    if not tickets:
        return (
            False,
            f"Please get a venue pass for {venue.name} before reserving a shuttle.",
        )

    statuses: list[str] = []
    for ticket in tickets:
        is_valid, v_status, _ = ticket_service.evaluate_ticket_validity(ticket, now_utc)
        if is_valid:
            return True, None
        statuses.append(v_status)

    if "expired" in statuses:
        return (
            False,
            f"Your pass for {venue.name} has expired. Please get a fresh demonstration venue pass before reserving a shuttle.",
        )
    if "revoked" in statuses:
        return (
            False,
            f"Your pass for {venue.name} is no longer valid. Please get an active venue pass before reserving a shuttle.",
        )
    return (
        False,
        f"Please get a venue pass for {venue.name} before reserving a shuttle.",
    )


def _visitor_has_valid_venue_pass(
    db: Session,
    user_id: str,
    venue_id: str,
    now_utc: datetime,
) -> bool:
    tickets = list(
        db.scalars(
            select(Ticket).where(
                Ticket.user_id == user_id,
                Ticket.venue_id == venue_id,
            )
        )
    )
    return any(ticket_service.evaluate_ticket_validity(t, now_utc)[0] for t in tickets)


def _gate_name_map(db: Session, venue_id: str) -> dict[str, str]:
    gates = list(db.scalars(select(EntranceGate).where(EntranceGate.venue_id == venue_id)))
    return {g.id: g.short_name for g in gates}


def _shuttle_availability_state(shuttle: Shuttle, now_utc: datetime) -> tuple[bool, str | None]:
    is_past = bool(shuttle.departure_at and _as_utc(shuttle.departure_at) <= now_utc)
    if shuttle.status == "Departed" or is_past:
        return False, "This shuttle has already departed."
    if shuttle.status == "Cancelled":
        return False, "This shuttle route has been cancelled."
    if shuttle.status == "Unavailable":
        return False, "This shuttle is temporarily unavailable."
    if shuttle.seats_remaining <= 0 or shuttle.status == "Full":
        return False, "This shuttle is currently full."
    return True, None


def _recompute_shuttle_capacity_status(shuttle: Shuttle) -> None:
    if shuttle.status in ("Departed", "Cancelled", "Unavailable"):
        return
    if shuttle.seats_remaining <= 0:
        shuttle.status = "Full"
    elif shuttle.seats_remaining <= max(5, shuttle.capacity // 4):
        shuttle.status = "Filling Fast"
    else:
        shuttle.status = "Available"


def _serialize_shuttle(
    shuttle: Shuttle,
    gate_names: dict[str, str],
    now_utc: datetime,
) -> ShuttleDetailSchema:
    is_bookable, unavailable_reason = _shuttle_availability_state(shuttle, now_utc)
    dep_ist = _format_ist(shuttle.departure_at, shuttle.departure_window)
    arr_ist = _format_ist(shuttle.estimated_arrival_at) if shuttle.estimated_arrival_at else None
    return ShuttleDetailSchema(
        id=shuttle.id,
        venue_id=shuttle.venue_id,
        route_name=shuttle.route_name,
        pickup_location=shuttle.pickup_location or shuttle.bay,
        dropoff_location=shuttle.dropoff_location or shuttle.bay,
        nearest_gate_id=shuttle.nearest_gate_id,
        nearest_gate_name=gate_names.get(shuttle.nearest_gate_id or ""),
        departure_window=shuttle.departure_window,
        departure_at=_as_utc(shuttle.departure_at) if shuttle.departure_at else None,
        estimated_arrival_at=(
            _as_utc(shuttle.estimated_arrival_at) if shuttle.estimated_arrival_at else None
        ),
        departure_ist_label=dep_ist,
        arrival_ist_label=arr_ist,
        bay=shuttle.bay,
        capacity=shuttle.capacity,
        seats_remaining=shuttle.seats_remaining,
        reserved_seats=max(0, shuttle.capacity - shuttle.seats_remaining),
        duration_mins=shuttle.duration_mins,
        is_accessible=shuttle.is_accessible,
        accessibility_detail=shuttle.accessibility_detail,
        status=shuttle.status,
        is_bookable=is_bookable,
        unavailable_reason=unavailable_reason,
        is_demo=shuttle.is_demo,
        updated_at=_as_utc(shuttle.updated_at),
    )


def _serialize_parking(
    parking: ParkingLocation,
    gate_names: dict[str, str],
    now_utc: datetime,
    stale_mins: int = 90,
) -> ParkingDetailSchema:
    available_spaces = max(0, parking.total_spaces - parking.occupied_spaces)
    acc_available = max(0, parking.accessible_total_spaces - parking.accessible_occupied_spaces)
    updated_utc = _as_utc(parking.updated_at)
    is_stale = (now_utc - updated_utc) > timedelta(minutes=stale_mins)
    return ParkingDetailSchema(
        id=parking.id,
        venue_id=parking.venue_id,
        zone_name=parking.zone_name,
        bay_label=parking.bay_label,
        total_spaces=parking.total_spaces,
        occupied_spaces=parking.occupied_spaces,
        available_spaces=available_spaces,
        occupancy_percent=parking.occupancy_percent,
        accessible_total_spaces=parking.accessible_total_spaces,
        accessible_occupied_spaces=parking.accessible_occupied_spaces,
        accessible_available_spaces=acc_available,
        nearest_gate_id=parking.nearest_gate_id,
        nearest_gate_name=gate_names.get(parking.nearest_gate_id or ""),
        distance_meters=parking.distance_meters,
        walking_time_mins=parking.walking_time_mins,
        operating_status=parking.operating_status,
        walk_note=parking.walk_note,
        exit_route=parking.exit_route,
        is_sample_user_pin=parking.is_sample_user_pin,
        is_stale=is_stale,
        is_demo=parking.is_demo,
        is_reservable=False,
        updated_at=updated_utc,
    )


def _serialize_reservation(
    db: Session,
    reservation: ShuttleReservation,
    shuttle: Shuttle | None = None,
    venue: Venue | None = None,
    user: User | None = None,
) -> ShuttleReservationSchema:
    if shuttle is None:
        shuttle = db.scalar(select(Shuttle).where(Shuttle.id == reservation.shuttle_id))
    if venue is None:
        venue = db.scalar(select(Venue).where(Venue.id == reservation.venue_id))
    if user is None:
        user = db.scalar(select(User).where(User.id == reservation.user_id))

    now_utc = _utc_now()
    departed = bool(
        shuttle
        and (
            shuttle.status == "Departed"
            or (shuttle.departure_at and _as_utc(shuttle.departure_at) <= now_utc)
        )
    )
    can_cancel = reservation.status in ("Reserved", "Sample Hold") and not departed

    if reservation.status == "Cancelled":
        status_message = "Reservation cancelled. Your seats have been released."
    elif departed:
        status_message = "This shuttle has already departed."
    elif reservation.status == "Sample Hold":
        status_message = "Sample demonstration reservation."
    else:
        status_message = "Confirmed! Arrive at the shuttle bay 10 minutes before departure."

    dep_at = _as_utc(shuttle.departure_at) if shuttle and shuttle.departure_at else None
    arr_at = _as_utc(shuttle.estimated_arrival_at) if shuttle and shuttle.estimated_arrival_at else None
    dep_window = reservation.departure_window_snapshot or (shuttle.departure_window if shuttle else "")

    return ShuttleReservationSchema(
        id=reservation.id,
        reservation_reference=reservation.reservation_reference or reservation.id.upper(),
        venue_id=reservation.venue_id,
        venue_name=venue.name if venue else reservation.venue_id,
        shuttle_id=reservation.shuttle_id,
        user_id=reservation.user_id,
        user_display_name=user.display_name if user else reservation.user_id,
        route_name=reservation.route_name_snapshot or (shuttle.route_name if shuttle else reservation.shuttle_id),
        pickup_location=(shuttle.pickup_location or shuttle.bay) if shuttle else "",
        dropoff_location=(shuttle.dropoff_location or shuttle.bay) if shuttle else "",
        bay=shuttle.bay if shuttle else "",
        departure_window=dep_window,
        departure_at=dep_at,
        estimated_arrival_at=arr_at,
        departure_ist_label=_format_ist(dep_at, dep_window),
        seats_reserved=reservation.seats_reserved,
        requires_accessible=reservation.requires_accessible,
        is_shuttle_accessible=shuttle.is_accessible if shuttle else False,
        notes=reservation.notes,
        status=reservation.status,
        can_cancel=can_cancel,
        status_message=status_message,
        cancelled_at=_as_utc(reservation.cancelled_at) if reservation.cancelled_at else None,
        created_at=_as_utc(reservation.created_at),
        is_demo=reservation.is_demo,
    )


def list_venue_shuttles(db: Session, venue_id: str) -> VenueShuttlesResponse:
    venue = _get_venue_or_404(db, venue_id)
    now_utc = _utc_now()
    gate_names = _gate_name_map(db, venue_id)
    shuttles = list(
        db.scalars(
            select(Shuttle)
            .where(Shuttle.venue_id == venue_id)
            .order_by(Shuttle.departure_at.asc().nulls_last(), Shuttle.id.asc())
        )
    )
    return VenueShuttlesResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        shuttles=[_serialize_shuttle(s, gate_names, now_utc) for s in shuttles],
        notice="Demonstration shuttle schedules and seat counts (Neon database-backed).",
    )


def list_venue_parking(db: Session, venue_id: str) -> VenueParkingResponse:
    venue = _get_venue_or_404(db, venue_id)
    settings = get_settings()
    now_utc = _utc_now()
    gate_names = _gate_name_map(db, venue_id)
    lots = list(
        db.scalars(
            select(ParkingLocation)
            .where(ParkingLocation.venue_id == venue_id)
            .order_by(ParkingLocation.is_sample_user_pin.desc(), ParkingLocation.walking_time_mins.asc(), ParkingLocation.id.asc())
        )
    )
    stale_mins = max(60, settings.gateflow_stale_telemetry_mins * 4)
    return VenueParkingResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        parking_locations=[_serialize_parking(lot, gate_names, now_utc, stale_mins) for lot in lots],
        occupancy_notice=PARKING_OCCUPANCY_NOTICE,
    )


def create_shuttle_reservation(
    db: Session,
    payload: CreateShuttleReservationRequest,
    actor: AuthenticatedUser,
    header_idempotency_key: str | None = None,
) -> tuple[ShuttleReservationSchema, bool]:
    if actor.role not in ("visitor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only visitors or venue administrators can reserve shuttle seats.",
        )

    venue = _get_venue_or_404(db, payload.venue_id)
    now_utc = _utc_now()

    if actor.role == "admin":
        if actor.venue_id != venue.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Administrators can only reserve shuttles within {actor.venue_id}.",
            )
    else:
        has_venue_ticket, pass_reason = _evaluate_visitor_venue_pass(
            db, actor.user_id, venue, now_utc
        )
        if not has_venue_ticket:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=pass_reason or f"Please get a venue pass for {venue.name} before reserving a shuttle.",
            )

    idem_key = (header_idempotency_key or payload.idempotency_key or "").strip() or None
    if idem_key:
        existing = db.scalar(
            select(ShuttleReservation).where(
                ShuttleReservation.user_id == actor.user_id,
                ShuttleReservation.idempotency_key == idem_key,
            )
        )
        if existing is not None:
            if existing.venue_id != payload.venue_id or existing.shuttle_id != payload.shuttle_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key was already used for a different shuttle reservation.",
                )
            return _serialize_reservation(db, existing, venue=venue), False

    shuttle = db.scalar(
        select(Shuttle)
        .where(Shuttle.id == payload.shuttle_id)
        .with_for_update()
    )
    if shuttle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Shuttle '{payload.shuttle_id}' was not found.",
        )
    if shuttle.venue_id != venue.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Selected shuttle does not belong to the requested venue.",
        )

    now_utc = _utc_now()
    is_bookable, unavailable_reason = _shuttle_availability_state(shuttle, now_utc)
    if not is_bookable:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=unavailable_reason or "Selected shuttle cannot be reserved.",
        )

    if payload.requires_accessible and not shuttle.is_accessible:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"{shuttle.route_name} does not offer accessible step-free boarding. "
                "Please choose an accessible shuttle route."
            ),
        )

    if shuttle.seats_remaining < payload.seats_reserved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Only {shuttle.seats_remaining} seats remain on {shuttle.route_name}."
            ),
        )

    # Atomic conditional seat decrement protects against overbooking across both PostgreSQL & SQLite
    dec_result = db.execute(
        update(Shuttle)
        .where(
            Shuttle.id == shuttle.id,
            Shuttle.seats_remaining >= payload.seats_reserved,
        )
        .values(seats_remaining=Shuttle.seats_remaining - payload.seats_reserved)
    )
    if dec_result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Not enough remaining seats on {shuttle.route_name}.",
        )
    db.refresh(shuttle)
    _recompute_shuttle_capacity_status(shuttle)

    venue_prefix = "".join(ch for ch in venue.id.upper() if ch.isalpha())[:3] or "VNU"
    res_id = f"shres-{uuid.uuid4().hex[:10]}"
    res_ref = f"SH-{venue_prefix}-{uuid.uuid4().hex[:5].upper()}"

    reservation = ShuttleReservation(
        id=res_id,
        reservation_reference=res_ref,
        idempotency_key=idem_key,
        venue_id=venue.id,
        shuttle_id=shuttle.id,
        user_id=actor.user_id,
        seats_reserved=payload.seats_reserved,
        route_name_snapshot=shuttle.route_name,
        departure_window_snapshot=shuttle.departure_window,
        requires_accessible=payload.requires_accessible,
        notes=payload.notes.strip(),
        status="Reserved",
        is_demo=True,
    )

    try:
        db.add(reservation)
        db.commit()
    except IntegrityError:
        db.rollback()
        if idem_key:
            existing = db.scalar(
                select(ShuttleReservation).where(
                    ShuttleReservation.user_id == actor.user_id,
                    ShuttleReservation.idempotency_key == idem_key,
                )
            )
            if existing is not None:
                return _serialize_reservation(db, existing, venue=venue), False
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not complete reservation due to a concurrent update. Please try again.",
        )

    db.refresh(reservation)
    db.refresh(shuttle)
    res_schema = _serialize_reservation(db, reservation, shuttle=shuttle, venue=venue)
    gate_names = _gate_name_map(db, shuttle.venue_id)
    shuttle_schema = _serialize_shuttle(shuttle, gate_names, _utc_now())
    _emit_shuttle_availability(shuttle_schema, source="shuttle_reservation")
    _emit_reservation_event("shuttle.reservation_created", res_schema, user_id=reservation.user_id)
    return res_schema, True


def list_shuttle_reservations(
    db: Session,
    actor: AuthenticatedUser,
    venue_id: str | None = None,
) -> list[ShuttleReservationSchema]:
    stmt = select(ShuttleReservation).order_by(ShuttleReservation.created_at.desc())

    if actor.role == "admin":
        if venue_id and venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrators can only view shuttle reservations for their assigned venue.",
            )
        stmt = stmt.where(ShuttleReservation.venue_id == actor.venue_id)
    else:
        stmt = stmt.where(ShuttleReservation.user_id == actor.user_id)
        if venue_id:
            stmt = stmt.where(ShuttleReservation.venue_id == venue_id)

    rows = list(db.scalars(stmt))
    return [_serialize_reservation(db, r) for r in rows]


def get_shuttle_reservation(
    db: Session,
    reservation_id: str,
    actor: AuthenticatedUser,
) -> ShuttleReservationSchema:
    reservation = db.scalar(
        select(ShuttleReservation).where(ShuttleReservation.id == reservation_id)
    )
    if reservation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Shuttle reservation '{reservation_id}' was not found.",
        )

    if actor.role == "admin":
        if reservation.venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-venue reservation access denied.",
            )
    elif reservation.user_id != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own shuttle reservations.",
        )

    return _serialize_reservation(db, reservation)


def cancel_shuttle_reservation(
    db: Session,
    reservation_id: str,
    actor: AuthenticatedUser,
) -> ShuttleReservationSchema:
    reservation = db.scalar(
        select(ShuttleReservation)
        .where(ShuttleReservation.id == reservation_id)
        .with_for_update()
    )
    if reservation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Shuttle reservation '{reservation_id}' was not found.",
        )

    if actor.role == "admin":
        if reservation.venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrators can only manage reservations within their assigned venue.",
            )
    elif reservation.user_id != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own shuttle reservations.",
        )

    if reservation.status == "Cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This shuttle reservation has already been cancelled.",
        )

    shuttle = db.scalar(
        select(Shuttle)
        .where(Shuttle.id == reservation.shuttle_id)
        .with_for_update()
    )
    if shuttle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated shuttle route was not found.",
        )

    now_utc = _utc_now()
    if shuttle.status == "Departed" or (shuttle.departure_at and _as_utc(shuttle.departure_at) <= now_utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel reservation after the shuttle has already departed.",
        )

    shuttle.seats_remaining = min(
        shuttle.capacity,
        shuttle.seats_remaining + reservation.seats_reserved,
    )
    _recompute_shuttle_capacity_status(shuttle)

    reservation.status = "Cancelled"
    reservation.cancelled_at = now_utc

    db.commit()
    db.refresh(reservation)
    db.refresh(shuttle)
    res_schema = _serialize_reservation(db, reservation, shuttle=shuttle)
    gate_names = _gate_name_map(db, shuttle.venue_id)
    shuttle_schema = _serialize_shuttle(shuttle, gate_names, _utc_now())
    _emit_shuttle_availability(shuttle_schema, source="shuttle_cancellation")
    _emit_reservation_event("shuttle.reservation_cancelled", res_schema, user_id=reservation.user_id)
    return res_schema


def get_transport_recommendations(
    db: Session,
    venue_id: str,
    ticket_id: str | None = None,
    require_accessible: bool = False,
    actor: AuthenticatedUser | None = None,
) -> TransportRecommendationsResponse:
    venue = _get_venue_or_404(db, venue_id)
    settings = get_settings()
    now_utc = _utc_now()

    gate_flow = gateflow_service.get_venue_gateflow(
        db, venue_id, ticket_id=ticket_id, actor=actor
    )
    gate_rec = gateflow_service.recommend_gate(
        db,
        venue_id,
        GateRecommendationRequest(
            ticket_id=ticket_id,
            require_accessible=require_accessible,
            reserve_allocation=False,
        ),
        actor=actor,
    )

    effective_accessible = bool(require_accessible or gate_rec.require_accessible)
    rec_gate_obj = gate_rec.recommended_gate.gate if gate_rec.recommended_gate else None
    recommended_gate_id = rec_gate_obj.id if rec_gate_obj else None
    recommended_gate_name = rec_gate_obj.short_name if rec_gate_obj else None
    recommended_gate_wait = rec_gate_obj.estimated_wait_minutes if rec_gate_obj else None
    recommended_gate_cong = rec_gate_obj.congestion_level if rec_gate_obj else None

    gate_status_map = {g.id: g for g in gate_flow.gates}
    gate_name_map = {g.id: g.short_name for g in gate_flow.gates}
    eligible_gate_ids = {g.id for g in gate_flow.gates if g.is_eligible and g.is_available}

    # --- Rank Shuttles ---
    shuttles = list(
        db.scalars(
            select(Shuttle)
            .where(Shuttle.venue_id == venue_id)
            .order_by(Shuttle.departure_at.asc().nulls_last(), Shuttle.id.asc())
        )
    )
    serialized_shuttles = [_serialize_shuttle(s, gate_name_map, now_utc) for s in shuttles]

    full_or_unavail = [s for s in serialized_shuttles if not s.is_bookable]
    bookable_shuttles = [s for s in serialized_shuttles if s.is_bookable]
    if effective_accessible:
        bookable_shuttles = [s for s in bookable_shuttles if s.is_accessible]

    ranked_shuttles: list[RecommendedShuttleOptionSchema] = []
    for s in bookable_shuttles:
        travel_comp = round(s.duration_mins * SHUTTLE_WEIGHTS["travel_duration_mins"], 2)

        nearest_gate = gate_status_map.get(s.nearest_gate_id or "")
        if s.nearest_gate_id and s.nearest_gate_id == recommended_gate_id:
            gate_penalty = 0.0
        elif s.nearest_gate_id and s.nearest_gate_id in eligible_gate_ids:
            gate_penalty = 3.0
        else:
            gate_penalty = 7.5
        if nearest_gate and nearest_gate.estimated_wait_minutes:
            gate_penalty += min(6.0, nearest_gate.estimated_wait_minutes * 0.25)
        gate_comp = round(gate_penalty * SHUTTLE_WEIGHTS["gate_alignment_and_congestion"], 2)

        if s.departure_at:
            mins_until = max(0.0, (_as_utc(s.departure_at) - now_utc).total_seconds() / 60.0)
            dep_wait = min(90.0, mins_until) * 0.1
        else:
            dep_wait = 4.0
        dep_comp = round(dep_wait * SHUTTLE_WEIGHTS["departure_wait_factor"], 2)

        seat_ratio = 1.0 - (s.seats_remaining / max(1, s.capacity))
        seat_comp = round((seat_ratio * 12.0) * SHUTTLE_WEIGHTS["seat_pressure_factor"], 2)

        total_score = round(travel_comp + gate_comp + dep_comp + seat_comp, 2)

        if s.nearest_gate_id == recommended_gate_id and recommended_gate_name:
            loc_phrase = f"and arrives near your recommended entrance ({recommended_gate_name})"
        elif s.nearest_gate_name and s.nearest_gate_id in eligible_gate_ids:
            loc_phrase = f"and stops near your eligible entrance ({s.nearest_gate_name})"
        else:
            loc_phrase = f"departing from {s.bay}"

        acc_phrase = " with step-free wheelchair boarding" if s.is_accessible else ""
        explanation = (
            f"This shuttle has {s.seats_remaining} seats left{acc_phrase} {loc_phrase}."
        )
        ranked_shuttles.append(
            RecommendedShuttleOptionSchema(
                shuttle=s,
                score=total_score,
                breakdown=ShuttleScoreBreakdownSchema(
                    travel_duration_component=travel_comp,
                    gate_alignment_component=gate_comp,
                    departure_wait_component=dep_comp,
                    seat_availability_component=seat_comp,
                    total_score=total_score,
                ),
                explanation=explanation,
            )
        )

    ranked_shuttles.sort(key=lambda item: (item.score, -item.shuttle.seats_remaining))
    rec_shuttle = ranked_shuttles[0] if ranked_shuttles else None
    alt_shuttles = ranked_shuttles[1:]

    if rec_shuttle is None:
        if effective_accessible:
            shuttle_guidance = (
                "No accessible step-free shuttle currently has open seats. Please contact venue transport staff for assistance."
            )
        else:
            shuttle_guidance = (
                "All scheduled shuttles are currently full or departed. Check back shortly or contact venue staff."
            )
    elif full_or_unavail:
        first_unavail = full_or_unavail[0]
        shuttle_guidance = (
            f"{first_unavail.route_name} is currently {first_unavail.status.lower()}. "
            f"{rec_shuttle.shuttle.route_name} is an available alternative with {rec_shuttle.shuttle.seats_remaining} seats left."
        )
    else:
        shuttle_guidance = rec_shuttle.explanation

    # --- Rank Parking ---
    lots = list(
        db.scalars(
            select(ParkingLocation)
            .where(ParkingLocation.venue_id == venue_id)
            .order_by(ParkingLocation.walking_time_mins.asc(), ParkingLocation.id.asc())
        )
    )
    stale_mins = max(60, settings.gateflow_stale_telemetry_mins * 4)
    serialized_lots = [_serialize_parking(lot, gate_name_map, now_utc, stale_mins) for lot in lots]

    eligible_lots: list[RecommendedParkingOptionSchema] = []
    for lot in serialized_lots:
        if lot.operating_status == "Closed" or lot.available_spaces <= 0:
            continue
        if effective_accessible and lot.accessible_available_spaces <= 0:
            continue

        walk_comp = round(lot.walking_time_mins * PARKING_WEIGHTS["walking_time_mins"], 2)
        nearest_gate = gate_status_map.get(lot.nearest_gate_id or "")
        if lot.nearest_gate_id and lot.nearest_gate_id == recommended_gate_id:
            gate_penalty = 0.0
        elif lot.nearest_gate_id and lot.nearest_gate_id in eligible_gate_ids:
            gate_penalty = 2.5
        else:
            gate_penalty = 6.5
        if nearest_gate and nearest_gate.estimated_wait_minutes:
            gate_penalty += min(5.0, nearest_gate.estimated_wait_minutes * 0.2)
        gate_comp = round(gate_penalty * PARKING_WEIGHTS["gate_alignment_and_congestion"], 2)

        occ_ratio = lot.occupied_spaces / max(1, lot.total_spaces)
        stale_penalty = 3.0 if lot.is_stale else 0.0
        occ_comp = round((occ_ratio * 20.0 + stale_penalty) * PARKING_WEIGHTS["occupancy_pressure_factor"], 2)

        total_score = round(walk_comp + gate_comp + occ_comp, 2)

        if lot.nearest_gate_id and lot.nearest_gate_id in eligible_gate_ids and lot.nearest_gate_name:
            target_gate_phrase = f"your eligible entrance ({lot.nearest_gate_name})"
        elif recommended_gate_name:
            target_gate_phrase = f"{recommended_gate_name}"
        else:
            target_gate_phrase = "venue entry"

        stale_note = " (occupancy update may be slightly delayed)" if lot.is_stale else ""
        acc_note = (
            f" · {lot.accessible_available_spaces} accessible bays open"
            if effective_accessible or lot.accessible_available_spaces > 0
            else ""
        )
        explanation = (
            f"{lot.zone_name} is a {lot.walking_time_mins} min walk from {target_gate_phrase} "
            f"with ~{lot.available_spaces} spaces available (simulated){acc_note}{stale_note}."
        )
        eligible_lots.append(
            RecommendedParkingOptionSchema(
                parking=lot,
                score=total_score,
                breakdown=ParkingScoreBreakdownSchema(
                    walking_time_component=walk_comp,
                    gate_alignment_component=gate_comp,
                    occupancy_component=occ_comp,
                    total_score=total_score,
                ),
                explanation=explanation,
            )
        )

    eligible_lots.sort(key=lambda item: (item.score, item.parking.walking_time_mins))
    rec_parking = eligible_lots[0] if eligible_lots else None
    alt_parking = eligible_lots[1:]

    if rec_parking is None:
        parking_guidance = (
            "No open parking areas match your current criteria. Please follow signage or ask venue parking staff."
        )
    else:
        parking_guidance = rec_parking.explanation

    if actor is None:
        has_eligible_pass = False
        eligibility_message = f"Sign in and get a pass for {venue.name} to reserve shuttle seats."
    elif actor.role == "visitor":
        has_eligible_pass, pass_reason = _evaluate_visitor_venue_pass(
            db, actor.user_id, venue, now_utc
        )
        eligibility_message = None if has_eligible_pass else pass_reason
    elif actor.role == "admin":
        has_eligible_pass = actor.venue_id == venue.id
        eligibility_message = (
            None
            if has_eligible_pass
            else f"Administrator shuttle management is limited to {actor.venue_id}."
        )
    else:
        has_eligible_pass = False
        eligibility_message = "Shuttle reservations are available for visitor accounts."

    return TransportRecommendationsResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        evaluated_at=now_utc,
        gate_id=recommended_gate_id,
        gate_name=recommended_gate_name,
        gate_wait_minutes=recommended_gate_wait,
        gate_congestion_level=recommended_gate_cong,
        ticket_id=gate_rec.ticket_id,
        has_eligible_pass=has_eligible_pass,
        eligibility_message=eligibility_message,
        require_accessible=effective_accessible,
        recommended_shuttle=rec_shuttle,
        alternative_shuttles=alt_shuttles,
        shuttle_guidance=shuttle_guidance,
        recommended_parking=rec_parking,
        alternative_parking=alt_parking,
        parking_guidance=parking_guidance,
        is_parking_reservable=False,
        weights_used={
            "shuttle": SHUTTLE_WEIGHTS,
            "parking": PARKING_WEIGHTS,
        },
        telemetry_notice=PARKING_OCCUPANCY_NOTICE,
    )


def update_admin_shuttle(
    db: Session,
    shuttle_id: str,
    payload: AdminShuttleUpdateRequest,
    actor: AuthenticatedUser,
) -> ShuttleDetailSchema:
    shuttle = db.scalar(select(Shuttle).where(Shuttle.id == shuttle_id))
    if shuttle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Shuttle '{shuttle_id}' was not found.",
        )
    if shuttle.venue_id != actor.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators can only manage shuttles for their assigned venue.",
        )

    if payload.seats_remaining is not None:
        if payload.seats_remaining > shuttle.capacity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Remaining seats cannot exceed shuttle capacity ({shuttle.capacity}).",
            )
        shuttle.seats_remaining = payload.seats_remaining

    if payload.departure_window is not None:
        shuttle.departure_window = payload.departure_window.strip()
    if payload.departure_at is not None:
        shuttle.departure_at = _as_utc(payload.departure_at)
        if payload.estimated_arrival_at is None:
            shuttle.estimated_arrival_at = shuttle.departure_at + timedelta(minutes=shuttle.duration_mins)
    if payload.estimated_arrival_at is not None:
        arr_utc = _as_utc(payload.estimated_arrival_at)
        if shuttle.departure_at and arr_utc <= _as_utc(shuttle.departure_at):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Estimated arrival time must be after departure time.",
            )
        shuttle.estimated_arrival_at = arr_utc

    if payload.bay is not None:
        shuttle.bay = payload.bay.strip()
    if payload.pickup_location is not None:
        shuttle.pickup_location = payload.pickup_location.strip()
    if payload.dropoff_location is not None:
        shuttle.dropoff_location = payload.dropoff_location.strip()
    if payload.is_accessible is not None:
        shuttle.is_accessible = payload.is_accessible

    if payload.status is not None:
        shuttle.status = payload.status
        if payload.status == "Full" and payload.seats_remaining is None:
            shuttle.seats_remaining = 0
        elif payload.status in ("Available", "Filling Fast") and shuttle.seats_remaining == 0 and payload.seats_remaining is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot mark shuttle Available when 0 seats remain without updating seats_remaining.",
            )
    elif payload.seats_remaining is not None:
        _recompute_shuttle_capacity_status(shuttle)

    shuttle.updated_at = _utc_now()
    db.commit()
    db.refresh(shuttle)
    gate_names = _gate_name_map(db, shuttle.venue_id)
    shuttle_schema = _serialize_shuttle(shuttle, gate_names, _utc_now())
    _emit_shuttle_availability(shuttle_schema, source="transport_admin")
    return shuttle_schema


def update_admin_parking(
    db: Session,
    parking_id: str,
    payload: AdminParkingUpdateRequest,
    actor: AuthenticatedUser,
) -> ParkingDetailSchema:
    parking = db.scalar(select(ParkingLocation).where(ParkingLocation.id == parking_id))
    if parking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking area '{parking_id}' was not found.",
        )
    if parking.venue_id != actor.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators can only update parking areas for their assigned venue.",
        )

    if payload.occupied_spaces is not None:
        if payload.occupied_spaces > parking.total_spaces:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Occupied spaces cannot exceed total capacity ({parking.total_spaces}).",
            )
        parking.occupied_spaces = payload.occupied_spaces
        parking.occupancy_percent = round((parking.occupied_spaces / parking.total_spaces) * 100)

    if payload.accessible_occupied_spaces is not None:
        if payload.accessible_occupied_spaces > parking.accessible_total_spaces:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Accessible occupied bays cannot exceed total accessible bays ({parking.accessible_total_spaces}).",
            )
        parking.accessible_occupied_spaces = payload.accessible_occupied_spaces

    if payload.walking_time_mins is not None:
        parking.walking_time_mins = payload.walking_time_mins
    if payload.walk_note is not None:
        parking.walk_note = payload.walk_note.strip()

    if payload.operating_status is not None:
        parking.operating_status = payload.operating_status
        if payload.operating_status == "Full" and payload.occupied_spaces is None:
            parking.occupied_spaces = parking.total_spaces
            parking.occupancy_percent = 100
    elif payload.occupied_spaces is not None and parking.operating_status != "Closed":
        if parking.occupied_spaces >= parking.total_spaces:
            parking.operating_status = "Full"
        elif parking.occupancy_percent >= 85:
            parking.operating_status = "Filling Fast"
        else:
            parking.operating_status = "Open"

    parking.updated_at = _utc_now()
    db.commit()
    db.refresh(parking)
    gate_names = _gate_name_map(db, parking.venue_id)
    settings = get_settings()
    stale_mins = max(60, settings.gateflow_stale_telemetry_mins * 4)
    parking_schema = _serialize_parking(parking, gate_names, _utc_now(), stale_mins)
    _emit_parking_occupancy(parking_schema)
    return parking_schema


def get_admin_transport_overview(
    db: Session,
    venue_id: str,
    actor: AuthenticatedUser,
) -> AdminTransportOverviewResponse:
    venue = _get_venue_or_404(db, venue_id)
    if actor.venue_id != venue.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators can only view transportation operations for their assigned venue.",
        )

    shuttles_resp = list_venue_shuttles(db, venue.id)
    parking_resp = list_venue_parking(db, venue.id)
    reservations = list_shuttle_reservations(db, actor, venue_id=venue.id)

    active_res = [r for r in reservations if r.status in ("Reserved", "Sample Hold")]
    total_reserved_seats = sum(r.seats_reserved for r in active_res)
    total_parking_cap = sum(p.total_spaces for p in parking_resp.parking_locations)
    total_parking_avail = sum(p.available_spaces for p in parking_resp.parking_locations)

    return AdminTransportOverviewResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        shuttles=shuttles_resp.shuttles,
        parking_locations=parking_resp.parking_locations,
        reservations=reservations,
        total_active_reservations=len(active_res),
        total_reserved_seats=total_reserved_seats,
        total_parking_available=total_parking_avail,
        total_parking_capacity=total_parking_cap,
        telemetry_notice=PARKING_OCCUPANCY_NOTICE,
    )


def _serialize_parking_pin(pin: ParkingPin) -> ParkingPinSchema:
    has_gps = pin.latitude is not None and pin.longitude is not None
    maps_url = (
        f"https://www.google.com/maps/search/?api=1&query={pin.latitude:.6f},{pin.longitude:.6f}"
        if has_gps
        else None
    )
    return ParkingPinSchema(
        id=pin.id,
        venue_id=pin.venue_id,
        user_id=pin.user_id,
        parking_location_id=pin.parking_location_id,
        area_label=pin.area_label,
        floor_level=pin.floor_level,
        zone_label=pin.zone_label,
        slot_number=pin.slot_number,
        notes=pin.notes,
        latitude=pin.latitude,
        longitude=pin.longitude,
        gps_accuracy_meters=pin.gps_accuracy_meters,
        location_source=pin.location_source,
        has_gps_coordinates=has_gps,
        maps_url=maps_url,
        is_reservation=False,
        created_at=_as_utc(pin.created_at),
        updated_at=_as_utc(pin.updated_at),
    )


def get_my_parking_pin(
    db: Session,
    venue_id: str,
    actor: AuthenticatedUser,
) -> ParkingPinSchema | None:
    venue = _get_venue_or_404(db, venue_id)
    pin = db.scalar(
        select(ParkingPin).where(
            ParkingPin.venue_id == venue.id,
            ParkingPin.user_id == actor.user_id,
        )
    )
    if pin is None:
        return None
    return _serialize_parking_pin(pin)


def upsert_my_parking_pin(
    db: Session,
    venue_id: str,
    payload: ParkingPinUpsertRequest,
    actor: AuthenticatedUser,
) -> ParkingPinSchema:
    if actor.role not in ("visitor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only visitors or venue administrators can save a personal car pin.",
        )
    venue = _get_venue_or_404(db, venue_id)
    parking_loc_id = (payload.parking_location_id or "").strip() or None
    if parking_loc_id is not None:
        loc = db.scalar(
            select(ParkingLocation).where(
                ParkingLocation.id == parking_loc_id,
                ParkingLocation.venue_id == venue.id,
            )
        )
        if loc is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected parking area does not belong to this venue.",
            )

    existing = db.scalar(
        select(ParkingPin).where(
            ParkingPin.venue_id == venue.id,
            ParkingPin.user_id == actor.user_id,
        )
    )
    now = _utc_now()
    if existing is None:
        pin = ParkingPin(
            id=f"pin-{uuid.uuid4().hex[:10]}",
            venue_id=venue.id,
            user_id=actor.user_id,
            parking_location_id=parking_loc_id,
            area_label=payload.area_label.strip(),
            floor_level=payload.floor_level.strip(),
            zone_label=payload.zone_label.strip(),
            slot_number=payload.slot_number.strip(),
            notes=payload.notes.strip(),
            latitude=payload.latitude,
            longitude=payload.longitude,
            gps_accuracy_meters=payload.gps_accuracy_meters,
            location_source=payload.location_source,
            created_at=now,
            updated_at=now,
        )
        db.add(pin)
    else:
        pin = existing
        pin.parking_location_id = parking_loc_id
        pin.area_label = payload.area_label.strip()
        pin.floor_level = payload.floor_level.strip()
        pin.zone_label = payload.zone_label.strip()
        pin.slot_number = payload.slot_number.strip()
        pin.notes = payload.notes.strip()
        pin.latitude = payload.latitude
        pin.longitude = payload.longitude
        pin.gps_accuracy_meters = payload.gps_accuracy_meters
        pin.location_source = payload.location_source
        pin.updated_at = now

    db.commit()
    db.refresh(pin)
    # Audit only non-GPS presence/source metadata; never broadcast private coordinates!
    realtime_service.sync_emit_event(
        event_type="parking.pin_saved",
        venue_id=venue.id,
        entity_id=pin.id,
        entity_type="parking_pin",
        source="parking_pin",
        ws_payload={},
        mongo_metadata={
            "pin_id": pin.id,
            "venue_id": venue.id,
            "location_source": pin.location_source,
            "has_gps_coordinates": pin.latitude is not None and pin.longitude is not None,
        },
        broadcast_ws=False,
    )
    return _serialize_parking_pin(pin)


def delete_my_parking_pin(
    db: Session,
    venue_id: str,
    actor: AuthenticatedUser,
) -> dict[str, bool | str]:
    venue = _get_venue_or_404(db, venue_id)
    pin = db.scalar(
        select(ParkingPin).where(
            ParkingPin.venue_id == venue.id,
            ParkingPin.user_id == actor.user_id,
        )
    )
    if pin is None:
        return {"deleted": False, "venue_id": venue.id}
    pin_id = pin.id
    db.delete(pin)
    db.commit()
    realtime_service.sync_emit_event(
        event_type="parking.pin_removed",
        venue_id=venue.id,
        entity_id=pin_id,
        entity_type="parking_pin",
        source="parking_pin",
        ws_payload={},
        mongo_metadata={"pin_id": pin_id, "venue_id": venue.id},
        broadcast_ws=False,
    )
    return {"deleted": True, "venue_id": venue.id}
