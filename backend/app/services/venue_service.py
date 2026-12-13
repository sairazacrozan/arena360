from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.security import AuthenticatedUser
from app.services import realtime_service, redis_service
from app.services.security_policy_data import get_venue_security_policy as lookup_security_policy
from app.models import (
    CongestionAlert,
    DeliveryLocation,
    DeliveryRunner,
    EntranceGate,
    MenuItem,
    ParkingLocation,
    Shuttle,
    Ticket,
    TicketGateEligibility,
    User,
    Vendor,
    Venue,
)
from app.schemas.arena import (
    CongestionAlertSchema,
    DeliveryLocationSchema,
    DeliveryRunnerSchema,
    EntranceGateSchema,
    MenuItemSchema,
    MenuItemAvailabilityUpdateRequest,
    ParkingLocationSchema,
    ShuttleSchema,
    TicketSummarySchema,
    VendorMenuResponse,
    VendorSchema,
    VenueDeliveryLocationsResponse,
    VenueDetailSchema,
    VenueGatesResponse,
    VenueRunnersResponse,
    VenueSecurityPolicySchema,
    VenueSummarySchema,
    VenueVendorsResponse,
)


def _get_venue_or_404(db: Session, venue_id: str) -> Venue:
    venue = db.scalar(select(Venue).where(Venue.id == venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{venue_id}' was not found.",
        )
    return venue


def _build_gate_schemas(db: Session, venue_id: str) -> tuple[list[EntranceGateSchema], str | None, str | None]:
    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue_id)
            .order_by(EntranceGate.wait_minutes.asc(), EntranceGate.id.asc())
        )
    )

    eligibility_rows = list(
        db.scalars(
            select(TicketGateEligibility).where(TicketGateEligibility.venue_id == venue_id)
        )
    )
    eligibility_map = {row.gate_id: row.is_eligible for row in eligibility_rows}

    gate_schemas: list[EntranceGateSchema] = []
    for gate in gates:
        is_eligible = eligibility_map.get(gate.id, True)
        schema = EntranceGateSchema(
            id=gate.id,
            venue_id=gate.venue_id,
            name=gate.name,
            short_name=gate.short_name,
            zone=gate.zone,
            operating_status=gate.operating_status,
            queue_length=gate.queue_length,
            wait_minutes=gate.wait_minutes,
            processing_rate_per_min=gate.processing_rate_per_min,
            open_counters=gate.open_counters,
            total_counters=gate.total_counters,
            is_accessible=gate.is_accessible,
            accessibility_detail=gate.accessibility_detail,
            directions=gate.directions,
            map_x=gate.map_x,
            map_y=gate.map_y,
            is_recommended=gate.is_recommended,
            is_eligible=is_eligible,
            is_demo=gate.is_demo,
        )
        gate_schemas.append(schema)

    open_eligible = [
        g
        for g in gate_schemas
        if g.is_eligible and g.operating_status not in ("Closed", "Restricted") and g.open_counters > 0
    ]
    recommended = next((g for g in open_eligible if g.is_recommended), None) or (
        open_eligible[0] if open_eligible else None
    )
    accessible_open = [g for g in open_eligible if g.is_accessible]
    accessible = accessible_open[0] if accessible_open else recommended

    return (
        gate_schemas,
        recommended.id if recommended else None,
        accessible.id if accessible else None,
    )


def list_venues(db: Session) -> list[VenueSummarySchema]:
    cached = redis_service.sync_get_json("venues:list")
    if isinstance(cached, list):
        return [VenueSummarySchema.model_validate(item) for item in cached]
    venues = list(db.scalars(select(Venue).order_by(Venue.name.asc())))
    result = [VenueSummarySchema.model_validate(v) for v in venues]
    redis_service.sync_set_json(
        "venues:list",
        [item.model_dump(mode="json") for item in result],
        get_settings().redis_venue_cache_ttl_seconds,
    )
    return result


def get_venue_detail(db: Session, venue_id: str) -> VenueDetailSchema:
    venue = _get_venue_or_404(db, venue_id)
    visitor = db.scalar(
        select(User)
        .where(User.venue_id == venue_id, User.role == "visitor")
        .order_by(User.id.asc())
    )
    gates, _, _ = _build_gate_schemas(db, venue_id)
    vendors = list(db.scalars(select(Vendor).where(Vendor.venue_id == venue_id).order_by(Vendor.name.asc())))
    locations = list(
        db.scalars(
            select(DeliveryLocation)
            .where(DeliveryLocation.venue_id == venue_id, DeliveryLocation.is_active.is_(True))
            .order_by(DeliveryLocation.id.asc())
        )
    )
    tickets = list(db.scalars(select(Ticket).where(Ticket.venue_id == venue_id).order_by(Ticket.id.asc())))
    shuttles = list(db.scalars(select(Shuttle).where(Shuttle.venue_id == venue_id).order_by(Shuttle.id.asc())))
    parking = list(
        db.scalars(
            select(ParkingLocation)
            .where(ParkingLocation.venue_id == venue_id)
            .order_by(ParkingLocation.is_sample_user_pin.desc(), ParkingLocation.id.asc())
        )
    )
    alerts = list(
        db.scalars(
            select(CongestionAlert)
            .where(CongestionAlert.venue_id == venue_id, CongestionAlert.is_active.is_(True))
            .order_by(CongestionAlert.id.asc())
        )
    )
    runners = list(
        db.scalars(
            select(DeliveryRunner)
            .where(DeliveryRunner.venue_id == venue_id)
            .order_by(DeliveryRunner.id.asc())
        )
    )

    return VenueDetailSchema(
        **VenueSummarySchema.model_validate(venue).model_dump(),
        visitor_id=visitor.id if visitor else "",
        visitor_name=visitor.display_name if visitor else "Guest",
        visitor_tier=visitor.membership_tier if visitor else "Day Pass",
        gates=gates,
        vendors=[VendorSchema.model_validate(v) for v in vendors],
        delivery_locations=[DeliveryLocationSchema.model_validate(loc) for loc in locations],
        tickets=[TicketSummarySchema.model_validate(t) for t in tickets],
        shuttles=[ShuttleSchema.model_validate(s) for s in shuttles],
        parking_locations=[ParkingLocationSchema.model_validate(p) for p in parking],
        alerts=[CongestionAlertSchema.model_validate(a) for a in alerts],
        runners=[DeliveryRunnerSchema.model_validate(r) for r in runners],
    )


def list_venue_gates(db: Session, venue_id: str) -> VenueGatesResponse:
    cache_key = f"venues:{venue_id}:gates"
    cached = redis_service.sync_get_json(cache_key)
    if isinstance(cached, dict):
        return VenueGatesResponse.model_validate(cached)
    _get_venue_or_404(db, venue_id)
    gates, recommended_id, accessible_id = _build_gate_schemas(db, venue_id)
    result = VenueGatesResponse(
        venue_id=venue_id,
        recommended_gate_id=recommended_id,
        accessible_gate_id=accessible_id,
        gates=gates,
    )
    redis_service.sync_set_json(
        cache_key,
        result.model_dump(mode="json"),
        get_settings().redis_gateflow_cache_ttl_seconds,
    )
    return result


def list_venue_vendors(db: Session, venue_id: str) -> VenueVendorsResponse:
    cache_key = f"venues:{venue_id}:vendors"
    cached = redis_service.sync_get_json(cache_key)
    if isinstance(cached, dict):
        return VenueVendorsResponse.model_validate(cached)
    _get_venue_or_404(db, venue_id)
    vendors = list(
        db.scalars(
            select(Vendor)
            .where(Vendor.venue_id == venue_id)
            .order_by(Vendor.name.asc())
        )
    )
    result = VenueVendorsResponse(
        venue_id=venue_id,
        vendors=[VendorSchema.model_validate(v) for v in vendors],
    )
    redis_service.sync_set_json(
        cache_key,
        result.model_dump(mode="json"),
        get_settings().redis_venue_cache_ttl_seconds,
    )
    return result


def list_venue_delivery_locations(db: Session, venue_id: str) -> VenueDeliveryLocationsResponse:
    cache_key = f"venues:{venue_id}:delivery_locations"
    cached = redis_service.sync_get_json(cache_key)
    if isinstance(cached, dict):
        return VenueDeliveryLocationsResponse.model_validate(cached)
    _get_venue_or_404(db, venue_id)
    locations = list(
        db.scalars(
            select(DeliveryLocation)
            .where(DeliveryLocation.venue_id == venue_id, DeliveryLocation.is_active.is_(True))
            .order_by(DeliveryLocation.id.asc())
        )
    )
    result = VenueDeliveryLocationsResponse(
        venue_id=venue_id,
        delivery_locations=[DeliveryLocationSchema.model_validate(loc) for loc in locations],
    )
    redis_service.sync_set_json(
        cache_key,
        result.model_dump(mode="json"),
        get_settings().redis_venue_cache_ttl_seconds,
    )
    return result


def list_venue_runners(db: Session, venue_id: str) -> VenueRunnersResponse:
    _get_venue_or_404(db, venue_id)
    runners = list(
        db.scalars(
            select(DeliveryRunner)
            .where(DeliveryRunner.venue_id == venue_id)
            .order_by(DeliveryRunner.id.asc())
        )
    )
    return VenueRunnersResponse(
        venue_id=venue_id,
        runners=[DeliveryRunnerSchema.model_validate(r) for r in runners],
    )


def get_vendor_menu(db: Session, vendor_id: str) -> VendorMenuResponse:
    vendor = db.scalar(select(Vendor).where(Vendor.id == vendor_id))
    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor '{vendor_id}' was not found.",
        )

    settings = get_settings()
    ttl = max(5, int(settings.redis_concession_cache_ttl_seconds))
    cache_key = redis_service.concession_menu_cache_key(vendor.venue_id, vendor.id)
    cached = redis_service.sync_get_json(cache_key)
    if isinstance(cached, dict) and cached.get("venue_id") == vendor.venue_id:
        return VendorMenuResponse.model_validate(cached)

    items = list(
        db.scalars(
            select(MenuItem)
            .where(
                MenuItem.venue_id == vendor.venue_id,
                MenuItem.vendor_id == vendor_id,
                MenuItem.is_available.is_(True),
            )
            .order_by(MenuItem.category.asc(), MenuItem.name.asc())
        )
    )
    result = VendorMenuResponse(
        vendor_id=vendor.id,
        venue_id=vendor.venue_id,
        vendor_name=vendor.name,
        avg_prep_mins=vendor.avg_prep_mins,
        items=[MenuItemSchema.model_validate(item) for item in items],
        cache_ttl_seconds=ttl,
    )
    redis_service.sync_set_json(
        cache_key,
        result.model_dump(mode="json"),
        ttl,
    )
    return result


def get_venue_security_policy(db: Session, venue_id: str) -> VenueSecurityPolicySchema:
    venue = _get_venue_or_404(db, venue_id)
    policy = lookup_security_policy(venue.id)
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Security guide for venue '{venue_id}' was not found.",
        )
    return VenueSecurityPolicySchema.model_validate(policy)


def list_vendor_menu_manage(
    db: Session,
    vendor_id: str,
    actor: AuthenticatedUser,
) -> VendorMenuResponse:
    if actor.role not in ("vendor", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vendor or admin role required.")
    if actor.role == "vendor" and actor.actor_id != vendor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another kitchen's menu.")
    vendor = db.scalar(select(Vendor).where(Vendor.id == vendor_id))
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Vendor '{vendor_id}' was not found.")
    if actor.role == "admin" and vendor.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue kitchen access denied.")

    items = list(
        db.scalars(
            select(MenuItem)
            .where(MenuItem.venue_id == vendor.venue_id, MenuItem.vendor_id == vendor.id)
            .order_by(MenuItem.category.asc(), MenuItem.name.asc())
        )
    )
    return VendorMenuResponse(
        vendor_id=vendor.id,
        venue_id=vendor.venue_id,
        vendor_name=vendor.name,
        avg_prep_mins=vendor.avg_prep_mins,
        items=[MenuItemSchema.model_validate(item) for item in items],
        cache_ttl_seconds=max(5, int(get_settings().redis_concession_cache_ttl_seconds)),
    )


def update_vendor_menu_item(
    db: Session,
    vendor_id: str,
    item_id: str,
    payload: MenuItemAvailabilityUpdateRequest,
    actor: AuthenticatedUser,
) -> MenuItemSchema:
    if actor.role not in ("vendor", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vendor or admin role required.")
    if actor.role == "vendor" and actor.actor_id != vendor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another kitchen's menu.")

    vendor = db.scalar(select(Vendor).where(Vendor.id == vendor_id))
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Vendor '{vendor_id}' was not found.")
    if actor.role == "admin" and vendor.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue kitchen update denied.")

    item = db.scalar(
        select(MenuItem).where(
            MenuItem.id == item_id,
            MenuItem.vendor_id == vendor.id,
            MenuItem.venue_id == vendor.venue_id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Menu item '{item_id}' was not found.")

    if payload.stock_quantity is not None:
        item.stock_quantity = payload.stock_quantity
        if payload.stock_quantity == 0 and payload.is_available is None:
            item.is_available = False
        elif payload.stock_quantity > 0 and payload.is_available is None and not item.is_available:
            item.is_available = True
    if payload.is_available is not None:
        item.is_available = payload.is_available

    outbox = realtime_service.enqueue_outbox_event(
        db,
        event_type="menu.availability_changed",
        venue_id=vendor.venue_id,
        entity_id=item.id,
        entity_type="menu_item",
        source="seatserve_inventory",
        payload={
            "menu_item_id": item.id,
            "vendor_id": vendor.id,
            "venue_id": vendor.venue_id,
            "name": item.name,
            "is_available": item.is_available,
            "stock_quantity": item.stock_quantity,
            "reason": "vendor_inventory_update",
        },
        broadcast_ws=True,
        invalidate_caches=False,
    )
    db.commit()
    db.refresh(item)
    redis_service.sync_invalidate_concession_caches(vendor.venue_id, [vendor.id])
    realtime_service.flush_outbox_events(db, [outbox.event_id])
    return MenuItemSchema.model_validate(item)
