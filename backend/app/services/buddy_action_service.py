"""Two-step safe action preparation, Redis replay protection, and server revalidation."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DeliveryLocation, MenuItem, Shuttle, Vendor, Venue
from app.schemas.arena import CreateCheckoutRequest, CreateOrderItemRequest
from app.schemas.buddy import (
    BuddyActionCancelResponse,
    BuddyActionConfirmResponse,
    BuddyPendingActionSchema,
)
from app.schemas.transport import CreateShuttleReservationRequest
from app.security import AuthenticatedUser
from app.services import buddy_memory_service, order_service, redis_service, transport_service


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return _utc_now()


async def prepare_food_order_action(
    *,
    db: Session,
    actor: AuthenticatedUser,
    venue: Venue,
    items: list[dict[str, Any]],
    delivery_location_id: str,
    delivery_mode: str = "immediate",
    scheduled_at_iso: str | None = None,
    customer_note: str = "",
) -> tuple[BuddyPendingActionSchema | None, str | None]:
    """Validate items/location/prices from DB and stage a single-use Redis action."""
    if actor.role not in ("visitor", "admin"):
        return None, "Only visitor or admin accounts can prepare food orders."

    if not redis_service.can_persist_secure_actions():
        return (
            None,
            "Order confirmation via Arena Buddy is temporarily disabled while Redis action protection is offline. Please place your order directly on the Food & Drinks page.",
        )

    loc = db.scalar(
        select(DeliveryLocation).where(
            DeliveryLocation.id == delivery_location_id,
            DeliveryLocation.venue_id == venue.id,
            DeliveryLocation.is_active.is_(True),
        )
    )
    if loc is None:
        return None, f"Delivery location '{delivery_location_id}' was not found or is inactive at {venue.name}."

    normalized_items: list[dict[str, Any]] = []
    vendors_cache: dict[str, Vendor] = {}
    total_inr = Decimal("0.00")

    if not items:
        return None, "Specify at least one menu item and quantity to prepare an order."

    for entry in items:
        item_id = str(entry.get("menu_item_id", "")).strip()
        qty = int(entry.get("quantity", 1))
        if qty < 1 or qty > 20:
            return None, "Item quantities must be between 1 and 20."
        menu_item = db.scalar(
            select(MenuItem).where(
                MenuItem.id == item_id,
                MenuItem.venue_id == venue.id,
                MenuItem.is_available.is_(True),
            )
        )
        if menu_item is None:
            return None, f"Menu item '{item_id}' is unavailable at {venue.name}."
        vendor = vendors_cache.get(menu_item.vendor_id)
        if vendor is None:
            vendor = db.scalar(select(Vendor).where(Vendor.id == menu_item.vendor_id))
            if vendor is None or not vendor.is_open:
                return None, f"Kitchen for '{menu_item.name}' is currently closed."
            vendors_cache[menu_item.vendor_id] = vendor

        line_total = (Decimal(menu_item.price_inr) * qty).quantize(Decimal("0.01"))
        total_inr += line_total
        normalized_items.append(
            {
                "menu_item_id": menu_item.id,
                "name": menu_item.name,
                "vendor_id": vendor.id,
                "vendor_name": vendor.name,
                "quantity": qty,
                "unit_price_inr": float(menu_item.price_inr),
                "line_total_inr": float(line_total),
            }
        )

    # Validate scheduled time up-front so visitors get immediate feedback before confirmation
    parsed_scheduled = None
    scheduled_label = "Immediate delivery (~12–18 min)"
    if delivery_mode == "scheduled":
        if not scheduled_at_iso:
            return None, "Please specify a future IST time slot for scheduled delivery."
        parsed_scheduled = _as_utc(scheduled_at_iso)
        _, scheduled_label = order_service._validate_scheduled_time(venue, parsed_scheduled)

    action_id = f"act-{uuid.uuid4().hex[:14]}"
    settings = get_settings()
    ttl = max(60, int(settings.buddy_action_ttl_seconds))
    expires_at = _utc_now() + timedelta(seconds=ttl)

    stored_payload = {
        "action_id": action_id,
        "action_type": "food_order",
        "user_id": actor.user_id,
        "venue_id": venue.id,
        "delivery_location_id": loc.id,
        "delivery_location_label": f"{loc.short_label} ({loc.type_label})",
        "delivery_mode": delivery_mode,
        "scheduled_at_iso": parsed_scheduled.isoformat() if parsed_scheduled else None,
        "scheduled_label": scheduled_label,
        "customer_note": (customer_note or "").strip()[:240],
        "items": normalized_items,
        "prepared_total_inr": float(total_inr),
        "expires_at": expires_at.isoformat(),
    }

    persisted = await redis_service.store_buddy_action(action_id, stored_payload, ttl_seconds=ttl)
    if not persisted:
        return (
            None,
            "Could not safely lock pending order action in Redis. Please complete your order on the Food & Drinks page.",
        )

    vendor_names = sorted({it["vendor_name"] for it in normalized_items})
    summary_items = ", ".join(f"{it['quantity']}x {it['name']}" for it in normalized_items)
    action_schema = BuddyPendingActionSchema(
        action_id=action_id,
        action_type="food_order",
        venue_id=venue.id,
        venue_name=venue.name,
        title=f"Confirm Food Order ({venue.name})",
        summary=f"{summary_items} → {loc.short_label} · {scheduled_label}",
        details={
            "items": normalized_items,
            "vendors": vendor_names,
            "delivery_location_id": loc.id,
            "delivery_location_label": loc.label,
            "delivery_mode": delivery_mode,
            "scheduled_for_label": scheduled_label,
            "is_simulated_payment": True,
        },
        total_inr=float(total_inr),
        expires_at=expires_at,
        status="pending",
        fallback_url="/food",
    )
    return action_schema, None


async def prepare_shuttle_reservation_action(
    *,
    db: Session,
    actor: AuthenticatedUser,
    venue: Venue,
    shuttle_id: str,
    seats_reserved: int = 1,
    requires_accessible: bool = False,
    notes: str = "",
) -> tuple[BuddyPendingActionSchema | None, str | None]:
    """Validate shuttle seat availability and stage a single-use Redis action."""
    if actor.role not in ("visitor", "admin"):
        return None, "Only visitor or admin accounts can prepare shuttle reservations."

    if not redis_service.can_persist_secure_actions():
        return (
            None,
            "Shuttle reservation confirmation via Arena Buddy is temporarily disabled while Redis action protection is offline. Please reserve directly on the Shuttle & Parking page.",
        )

    shuttle = db.scalar(
        select(Shuttle).where(Shuttle.id == shuttle_id, Shuttle.venue_id == venue.id)
    )
    if shuttle is None:
        return None, f"Shuttle '{shuttle_id}' was not found at {venue.name}."

    now_utc = _utc_now()
    bookable, reason = transport_service._shuttle_availability_state(shuttle, now_utc)
    if not bookable:
        return None, reason or f"{shuttle.route_name} cannot accept reservations right now."
    if shuttle.seats_remaining < seats_reserved:
        return None, f"Only {shuttle.seats_remaining} seats remain on {shuttle.route_name}."
    if requires_accessible and not shuttle.is_accessible:
        return None, f"{shuttle.route_name} is not wheelchair accessible."

    if actor.role == "visitor":
        has_pass, pass_reason = transport_service._evaluate_visitor_venue_pass(
            db, actor.user_id, venue, now_utc
        )
        if not has_pass:
            return (
                None,
                pass_reason
                or f"You need an eligible {venue.name} pass before reserving a shuttle. You can issue a free demonstration pass on My Passes or Shuttle & Parking.",
            )

    action_id = f"act-{uuid.uuid4().hex[:14]}"
    settings = get_settings()
    ttl = max(60, int(settings.buddy_action_ttl_seconds))
    expires_at = now_utc + timedelta(seconds=ttl)

    stored_payload = {
        "action_id": action_id,
        "action_type": "shuttle_reservation",
        "user_id": actor.user_id,
        "venue_id": venue.id,
        "shuttle_id": shuttle.id,
        "route_name": shuttle.route_name,
        "departure_window": shuttle.departure_window,
        "pickup_location": shuttle.pickup_location,
        "dropoff_location": shuttle.dropoff_location,
        "seats_reserved": seats_reserved,
        "requires_accessible": requires_accessible,
        "notes": (notes or "").strip()[:240],
        "expires_at": expires_at.isoformat(),
    }

    persisted = await redis_service.store_buddy_action(action_id, stored_payload, ttl_seconds=ttl)
    if not persisted:
        return (
            None,
            "Could not safely lock pending shuttle action in Redis. Please reserve directly on the Shuttle & Parking page.",
        )

    action_schema = BuddyPendingActionSchema(
        action_id=action_id,
        action_type="shuttle_reservation",
        venue_id=venue.id,
        venue_name=venue.name,
        title=f"Confirm Shuttle Reservation ({venue.name})",
        summary=f"{shuttle.route_name} · {seats_reserved} {'seat' if seats_reserved == 1 else 'seats'} ({shuttle.departure_window})",
        details={
            "shuttle_id": shuttle.id,
            "route_name": shuttle.route_name,
            "pickup_location": shuttle.pickup_location,
            "dropoff_location": shuttle.dropoff_location,
            "departure_window": shuttle.departure_window,
            "bay": shuttle.bay,
            "seats_reserved": seats_reserved,
            "requires_accessible": requires_accessible,
            "is_shuttle_accessible": shuttle.is_accessible,
        },
        total_inr=None,
        expires_at=expires_at,
        status="pending",
        fallback_url="/shuttle-parking",
    )
    return action_schema, None


async def confirm_pending_action(
    *,
    db: Session,
    action_id: str,
    actor: AuthenticatedUser,
) -> BuddyActionConfirmResponse:
    """Verify ownership, atomically consume Redis action, revalidate DB state, and execute."""
    if not redis_service.can_persist_secure_actions():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Action confirmation is unavailable while Redis action protection is offline.",
        )

    peek = await redis_service.get_buddy_action(action_id)
    if peek is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending action was not found, has expired, or was already processed.",
        )
    if peek.get("user_id") != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to confirm another visitor's pending action.",
        )

    consumed = await redis_service.consume_buddy_action(action_id)
    if consumed is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This action has already been processed or expired.",
        )

    if _as_utc(consumed.get("expires_at")) <= _utc_now():
        await buddy_memory_service.update_action_status_in_history(
            user_id=actor.user_id,
            action_id=action_id,
            new_status="expired",
        )
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This prepared action expired. Ask Arena Buddy to prepare a fresh one.",
        )

    action_type = consumed.get("action_type")
    venue_id = str(consumed.get("venue_id"))
    idem_key = f"buddy-{action_id}"

    if action_type == "food_order":
        checkout_req = CreateCheckoutRequest(
            venue_id=venue_id,
            user_id=actor.user_id,
            delivery_location_id=str(consumed["delivery_location_id"]),
            delivery_mode=str(consumed.get("delivery_mode", "immediate")),
            scheduled_at=_as_utc(consumed["scheduled_at_iso"]) if consumed.get("scheduled_at_iso") else None,
            customer_note=str(consumed.get("customer_note", "")),
            items=[
                CreateOrderItemRequest(
                    menu_item_id=str(it["menu_item_id"]),
                    quantity=int(it["quantity"]),
                )
                for it in consumed.get("items", [])
            ],
            idempotency_key=idem_key,
        )
        checkout_resp, _ = await asyncio.to_thread(
            order_service.create_checkout, db, checkout_req, actor, idem_key
        )
        await buddy_memory_service.update_action_status_in_history(
            user_id=actor.user_id,
            action_id=action_id,
            new_status="confirmed",
        )
        order_refs = [o.order_reference for o in checkout_resp.orders]
        return BuddyActionConfirmResponse(
            action_id=action_id,
            action_type="food_order",
            message=f"Demo order confirmed! Reference: {checkout_resp.checkout_reference}.",
            transaction_reference=checkout_resp.checkout_reference,
            secondary_references=order_refs,
            venue_id=venue_id,
            total_inr=float(checkout_resp.combined_total_inr),
            destination_path="/food",
            destination_label="Track order in SeatServe",
        )

    if action_type == "shuttle_reservation":
        res_req = CreateShuttleReservationRequest(
            venue_id=venue_id,
            shuttle_id=str(consumed["shuttle_id"]),
            seats_reserved=int(consumed["seats_reserved"]),
            requires_accessible=bool(consumed.get("requires_accessible", False)),
            notes=str(consumed.get("notes", "")),
            idempotency_key=idem_key,
        )
        res_resp, _ = await asyncio.to_thread(
            transport_service.create_shuttle_reservation, db, res_req, actor, idem_key
        )
        await buddy_memory_service.update_action_status_in_history(
            user_id=actor.user_id,
            action_id=action_id,
            new_status="confirmed",
        )
        return BuddyActionConfirmResponse(
            action_id=action_id,
            action_type="shuttle_reservation",
            message=f"Shuttle seats reserved! Reference: {res_resp.reservation_reference}.",
            transaction_reference=res_resp.reservation_reference,
            secondary_references=[res_resp.route_name],
            venue_id=venue_id,
            total_inr=None,
            destination_path="/shuttle-parking",
            destination_label="View in Shuttle & Parking",
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported pending action type.",
    )


async def cancel_pending_action(
    *,
    action_id: str,
    actor: AuthenticatedUser,
) -> BuddyActionCancelResponse:
    """Cancel a pending action without executing any database mutation."""
    peek = await redis_service.get_buddy_action(action_id)
    if peek is None:
        # Even if expired/already absent, update history cleanly if owned and report cancelled
        await buddy_memory_service.update_action_status_in_history(
            user_id=actor.user_id,
            action_id=action_id,
            new_status="cancelled",
        )
        return BuddyActionCancelResponse(
            action_id=action_id,
            message="Pending action was cancelled (no order or reservation was placed).",
        )

    if peek.get("user_id") != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel another visitor's pending action.",
        )

    await redis_service.delete_buddy_action(action_id)
    await buddy_memory_service.update_action_status_in_history(
        user_id=actor.user_id,
        action_id=action_id,
        new_status="cancelled",
    )
    return BuddyActionCancelResponse(
        action_id=action_id,
        message="Cancelled. No order or shuttle reservation was placed.",
    )
