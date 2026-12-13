"""Allowlisted, Pydantic-validated AI tools grounded strictly in ARENA360 backend services."""
import asyncio
from dataclasses import dataclass, field
from typing import Any
from fastapi import HTTPException
from google.genai import types
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DeliveryLocation, MenuItem, Vendor, Venue
from app.schemas.buddy import (
    BuddyPendingActionSchema,
    BuddyRecommendationCardSchema,
    BuddyToolExecutionSummarySchema,
)
from app.schemas.gateflow import GateRecommendationRequest
from app.security import AuthenticatedUser
from app.services import (
    buddy_action_service,
    gateflow_service,
    order_service,
    security_policy_data,
    ticket_service,
    transport_service,
    venue_service,
)


@dataclass
class BuddyToolContext:
    db: Session
    actor: AuthenticatedUser
    venue: Venue
    default_delivery_location_id: str | None = None
    default_require_accessible: bool = False
    cards: list[BuddyRecommendationCardSchema] = field(default_factory=list)
    tool_executions: list[BuddyToolExecutionSummarySchema] = field(default_factory=list)
    pending_action: BuddyPendingActionSchema | None = None


# --- Strict Pydantic Tool Argument Schemas ---

class EmptyArgs(BaseModel):
    pass


class SearchMenuItemsArgs(BaseModel):
    query: str | None = Field(default=None, max_length=80)
    dietary: str | None = Field(default=None, max_length=40)
    max_price_inr: float | None = Field(default=None, gt=0, le=10000)
    category: str | None = Field(default=None, max_length=40)
    vendor_id: str | None = Field(default=None, max_length=64)


class DeliveryLocationsArgs(BaseModel):
    location_type: str | None = Field(default=None, max_length=32)


class MyOrdersArgs(BaseModel):
    status_filter: str | None = Field(default=None, max_length=32)


class OrderStatusArgs(BaseModel):
    order_reference_or_id: str = Field(..., min_length=2, max_length=64)


class OrderItemArg(BaseModel):
    menu_item_id: str = Field(..., min_length=2, max_length=64)
    quantity: int = Field(default=1, ge=1, le=20)


class PrepareFoodOrderArgs(BaseModel):
    items: list[OrderItemArg] = Field(..., min_length=1, max_length=12)
    delivery_location_id: str | None = Field(default=None, max_length=64)
    delivery_mode: str = Field(default="immediate", pattern=r"^(immediate|scheduled)$")
    scheduled_at_iso: str | None = Field(default=None, max_length=64)
    customer_note: str = Field(default="", max_length=240)


class EntranceRecommendationArgs(BaseModel):
    require_accessible: bool | None = None
    party_size: int = Field(default=1, ge=1, le=10)


class GateForecastArgs(BaseModel):
    gate_id: str = Field(..., min_length=2, max_length=64)


class ConcessionAvailabilityArgs(BaseModel):
    vendor_id: str | None = Field(default=None, max_length=64)
    query: str | None = Field(default=None, max_length=80)


class ShuttleAvailabilityArgs(BaseModel):
    min_seats: int = Field(default=1, ge=1, le=6)
    require_accessible: bool | None = None


class AccessibleOnlyArgs(BaseModel):
    require_accessible: bool | None = None


class PrepareShuttleReservationArgs(BaseModel):
    shuttle_id: str = Field(..., min_length=2, max_length=64)
    seats_reserved: int = Field(default=1, ge=1, le=6)
    requires_accessible: bool | None = None
    notes: str = Field(default="", max_length=240)


# --- Tool Helper Builders ---

def _first_valid_ticket_id(ctx: BuddyToolContext) -> str | None:
    if ctx.actor.role != "visitor":
        return None
    passes = ticket_service.list_tickets_for_actor(ctx.db, ctx.actor, venue_id=ctx.venue.id)
    active = [p for p in passes if p.is_currently_valid]
    if active:
        return active[0].id
    return passes[0].id if passes else None


def _upsert_card(ctx: BuddyToolContext, new_card: BuddyRecommendationCardSchema) -> None:
    ctx.cards = [c for c in ctx.cards if c.card_type != new_card.card_type]
    ctx.cards.append(new_card)


# --- Synchronous DB Tool Implementations (called via asyncio.to_thread) ---

def _tool_get_venue_details(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    vendors = venue_service.list_venue_vendors(ctx.db, ctx.venue.id).vendors
    gates = venue_service.list_venue_gates(ctx.db, ctx.venue.id).gates
    shuttles = transport_service.list_venue_shuttles(ctx.db, ctx.venue.id).shuttles
    return {
        "venue_id": ctx.venue.id,
        "name": ctx.venue.name,
        "venue_type": ctx.venue.venue_type,
        "type_label": ctx.venue.type_label,
        "city": ctx.venue.city,
        "event_title": ctx.venue.event_title,
        "event_subtitle": ctx.venue.event_subtitle,
        "hours_display": ctx.venue.hours_display,
        "opens_at_ist": ctx.venue.opens_at_ist,
        "closes_at_ist": ctx.venue.closes_at_ist,
        "counts": {
            "open_vendors": sum(1 for v in vendors if v.is_open),
            "entrance_gates": len(gates),
            "shuttle_routes": len(shuttles),
        },
        "simulated_time_savings": {
            "food_mins": ctx.venue.time_saved_food_mins,
            "gate_mins": ctx.venue.time_saved_gate_mins,
        },
    }


def _tool_get_venue_facilities(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    locations = venue_service.list_venue_delivery_locations(ctx.db, ctx.venue.id).delivery_locations
    vendors = venue_service.list_venue_vendors(ctx.db, ctx.venue.id).vendors
    parking = transport_service.list_venue_parking(ctx.db, ctx.venue.id).parking_locations
    shuttles = transport_service.list_venue_shuttles(ctx.db, ctx.venue.id).shuttles

    location_types = sorted({f"{loc.type_label} ({loc.location_type})" for loc in locations})
    return {
        "venue_id": ctx.venue.id,
        "venue_name": ctx.venue.name,
        "hours_ist": ctx.venue.hours_display,
        "delivery_zone_types": location_types,
        "sample_delivery_spots": [loc.short_label for loc in locations[:5]],
        "dining_kitchens": [
            {"name": v.name, "area": v.area, "specialty": v.specialty, "is_open": v.is_open}
            for v in vendors
        ],
        "shuttle_bays": sorted({s.bay for s in shuttles}),
        "parking_zones": [
            {"zone_name": p.zone_name, "bay_label": p.bay_label, "status": p.operating_status}
            for p in parking
        ],
    }


def _tool_get_venue_accessibility(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    flow = gateflow_service.get_venue_gateflow(ctx.db, ctx.venue.id, actor=ctx.actor)
    shuttles = transport_service.list_venue_shuttles(ctx.db, ctx.venue.id).shuttles
    parking = transport_service.list_venue_parking(ctx.db, ctx.venue.id).parking_locations

    acc_gates = [
        {
            "gate_id": g.id,
            "name": g.name,
            "operating_status": g.operating_status,
            "wait_display": g.wait_display,
            "is_eligible": g.is_eligible,
            "accessibility_detail": g.accessibility_detail,
            "directions": g.directions,
        }
        for g in flow.gates
        if g.is_accessible
    ]
    acc_shuttles = [
        {
            "shuttle_id": s.id,
            "route_name": s.route_name,
            "seats_remaining": s.seats_remaining,
            "accessibility_detail": s.accessibility_detail,
        }
        for s in shuttles
        if s.is_accessible
    ]
    acc_parking = [
        {
            "zone_name": p.zone_name,
            "accessible_available_spaces": p.accessible_available_spaces,
            "accessible_total_spaces": p.accessible_total_spaces,
            "walking_time_mins": p.walking_time_mins,
        }
        for p in parking
    ]
    return {
        "venue_name": ctx.venue.name,
        "accessible_entrances": acc_gates,
        "accessible_shuttles": acc_shuttles,
        "accessible_parking_note": "Simulated occupancy figures.",
        "accessible_parking": acc_parking,
    }


def _tool_search_menu_items(ctx: BuddyToolContext, args: SearchMenuItemsArgs) -> dict[str, Any]:
    vendors = {
        v.id: v
        for v in db_vendors(ctx.db, ctx.venue.id)
    }
    stmt = (
        select(MenuItem)
        .where(
            MenuItem.venue_id == ctx.venue.id,
            MenuItem.is_available.is_(True),
            MenuItem.stock_quantity > 0,
        )
        .order_by(MenuItem.price_inr.asc(), MenuItem.name.asc())
    )
    if args.vendor_id:
        stmt = stmt.where(MenuItem.vendor_id == args.vendor_id.strip())
    rows = list(ctx.db.scalars(stmt))

    matches = []
    q = (args.query or "").strip().lower()
    diet_q = (args.dietary or "").strip().lower()
    cat_q = (args.category or "").strip().lower()

    for item in rows:
        vendor = vendors.get(item.vendor_id)
        if not vendor or not vendor.is_open:
            continue
        price = float(item.price_inr)
        if args.max_price_inr is not None and price > args.max_price_inr:
            continue
        if q:
            haystack = f"{item.name} {item.description} {item.category} {vendor.name}".lower()
            if q not in haystack:
                continue
        if diet_q:
            dlabel = (item.dietary_label or "").lower()
            if diet_q in ("veg", "vegetarian"):
                if "veg" not in dlabel and "vegan" not in dlabel:
                    continue
            elif diet_q not in dlabel:
                continue
        if cat_q and cat_q not in (item.category or "").lower():
            continue

        matches.append(
            {
                "menu_item_id": item.id,
                "name": item.name,
                "vendor_id": vendor.id,
                "vendor_name": vendor.name,
                "category": item.category,
                "price_inr": price,
                "stock_quantity": int(item.stock_quantity),
                "dietary_label": item.dietary_label,
                "prep_time_mins": item.prep_time_mins,
                "description": item.description,
            }
        )

    if matches:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="menu_items",
                title=f"SeatServe Menu Picks · {ctx.venue.name}",
                subtitle=f"{len(matches)} available {'item' if len(matches) == 1 else 'items'} with live menu prices",
                badge="SeatServe",
                items=matches[:6],
                cta_label="Open full menu",
                cta_path="/food",
            ),
        )

    return {
        "venue_name": ctx.venue.name,
        "count": len(matches),
        "items": matches[:12],
        "allergen_notice": (
            "Dietary tags reflect catalog metadata only; guests with severe food allergies should confirm directly with kitchen staff."
        ),
    }


def db_vendors(db: Session, venue_id: str) -> list[Vendor]:
    return list(db.scalars(select(Vendor).where(Vendor.venue_id == venue_id).order_by(Vendor.name.asc())))


def _tool_get_available_vendors(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    vendors = venue_service.list_venue_vendors(ctx.db, ctx.venue.id).vendors
    return {
        "venue_name": ctx.venue.name,
        "vendors": [
            {
                "vendor_id": v.id,
                "name": v.name,
                "specialty": v.specialty,
                "area": v.area,
                "avg_prep_mins": v.avg_prep_mins,
                "queue_wait_mins": v.queue_wait_mins,
                "is_open": v.is_open,
            }
            for v in vendors
        ],
    }


def _tool_get_delivery_locations(ctx: BuddyToolContext, args: DeliveryLocationsArgs) -> dict[str, Any]:
    locs = venue_service.list_venue_delivery_locations(ctx.db, ctx.venue.id).delivery_locations
    if args.location_type:
        lt = args.location_type.strip().lower()
        locs = [loc for loc in locs if loc.location_type.lower() == lt]
    return {
        "venue_name": ctx.venue.name,
        "delivery_locations": [
            {
                "delivery_location_id": loc.id,
                "location_type": loc.location_type,
                "type_label": loc.type_label,
                "short_label": loc.short_label,
                "label": loc.label,
                "runner_note": loc.runner_note,
            }
            for loc in locs
        ],
    }


def _tool_get_my_orders(ctx: BuddyToolContext, args: MyOrdersArgs) -> dict[str, Any]:
    orders = order_service.list_orders_for_actor(
        ctx.db,
        actor=ctx.actor,
        venue_id=ctx.venue.id,
        user_id=ctx.actor.user_id if ctx.actor.role == "visitor" else None,
    )
    if args.status_filter:
        sf = args.status_filter.strip().lower()
        orders = [o for o in orders if o.status.lower() == sf]

    summaries = [
        {
            "order_id": o.id,
            "order_reference": o.order_reference,
            "checkout_reference": o.checkout_reference,
            "vendor_name": o.vendor_name,
            "status": o.status,
            "status_label": o.status_label,
            "status_message": o.status_message,
            "total_inr": float(o.total_inr),
            "delivery_location_label": o.delivery_location_label,
            "scheduled_for_label": o.scheduled_for_label,
            "runner_name": o.delivery.runner_name if o.delivery else None,
        }
        for o in orders[:6]
    ]
    if summaries:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="orders",
                title="Your SeatServe Orders",
                subtitle=f"{len(summaries)} recent {'order' if len(summaries) == 1 else 'orders'} at {ctx.venue.name}",
                badge="Order Tracking",
                items=summaries[:4],
                cta_label="View order tracker",
                cta_path="/food",
            ),
        )
    return {"venue_name": ctx.venue.name, "count": len(orders), "orders": summaries}


def _tool_get_order_status(ctx: BuddyToolContext, args: OrderStatusArgs) -> dict[str, Any]:
    orders = order_service.list_orders_for_actor(
        ctx.db,
        actor=ctx.actor,
        venue_id=None,
        user_id=ctx.actor.user_id if ctx.actor.role == "visitor" else None,
    )
    ref = args.order_reference_or_id.strip().lower()
    matched = [
        o
        for o in orders
        if o.id.lower() == ref
        or o.order_reference.lower() == ref
        or (o.checkout_reference and o.checkout_reference.lower() == ref)
    ]
    if not matched:
        return {"found": False, "message": f"No order matching '{args.order_reference_or_id}' found on your account."}

    summaries = [
        {
            "order_id": o.id,
            "order_reference": o.order_reference,
            "vendor_name": o.vendor_name,
            "status": o.status,
            "status_label": o.status_label,
            "status_message": o.status_message,
            "total_inr": float(o.total_inr),
            "delivery_location_label": o.delivery_location_label,
            "runner_name": o.delivery.runner_name if o.delivery else None,
        }
        for o in matched
    ]
    _upsert_card(
        ctx,
        BuddyRecommendationCardSchema(
            card_type="orders",
            title="Order Status",
            subtitle=summaries[0]["status_message"],
            badge=summaries[0]["status_label"],
            items=summaries,
            cta_label="Open order tracker",
            cta_path="/food",
        ),
    )
    return {"found": True, "orders": summaries}


def _tool_get_gate_conditions(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    flow = gateflow_service.get_venue_gateflow(ctx.db, ctx.venue.id, actor=ctx.actor)
    return {
        "venue_name": flow.venue_name,
        "telemetry_notice": flow.telemetry_notice,
        "summary": {
            "total_waiting": flow.summary.total_waiting,
            "average_wait_minutes": flow.summary.average_wait_minutes,
            "open_gates_count": flow.summary.open_gates_count,
            "closed_gates_count": flow.summary.closed_gates_count,
        },
        "gates": [
            {
                "gate_id": g.id,
                "name": g.name,
                "short_name": g.short_name,
                "operating_status": g.operating_status,
                "congestion_level": g.congestion_level,
                "friendly_label": g.friendly_congestion_label,
                "estimated_wait_minutes": g.estimated_wait_minutes,
                "wait_display": g.wait_display,
                "queue_length": g.queue_length,
                "is_accessible": g.is_accessible,
                "is_eligible": g.is_eligible,
                "is_stale": g.is_stale,
                "freshness_status": g.freshness_status,
            }
            for g in flow.gates
        ],
    }


def _tool_recommend_entrance(ctx: BuddyToolContext, args: EntranceRecommendationArgs) -> dict[str, Any]:
    need_acc = (
        args.require_accessible
        if args.require_accessible is not None
        else ctx.default_require_accessible
    )
    ticket_id = _first_valid_ticket_id(ctx)
    rec = gateflow_service.recommend_gate(
        ctx.db,
        ctx.venue.id,
        GateRecommendationRequest(
            ticket_id=ticket_id,
            user_id=ctx.actor.user_id if ctx.actor.role == "visitor" else None,
            require_accessible=need_acc,
            party_size=args.party_size,
            reserve_allocation=False,
        ),
        actor=ctx.actor,
    )

    if rec.has_recommendation and rec.recommended_gate:
        best = rec.recommended_gate.gate
        card_items = [
            {
                "gate_id": best.id,
                "name": best.name,
                "short_name": best.short_name,
                "wait_display": best.wait_display,
                "estimated_wait_minutes": best.estimated_wait_minutes,
                "walk_time_mins": best.walk_time_mins,
                "friendly_label": best.friendly_congestion_label,
                "is_accessible": best.is_accessible,
                "accessibility_detail": best.accessibility_detail,
                "directions": best.directions,
                "potential_time_savings_mins": rec.potential_time_savings_mins,
            }
        ]
        for alt in rec.alternative_gates[:2]:
            card_items.append(
                {
                    "gate_id": alt.gate.id,
                    "name": alt.gate.name,
                    "short_name": alt.gate.short_name,
                    "wait_display": alt.gate.wait_display,
                    "walk_time_mins": alt.gate.walk_time_mins,
                    "friendly_label": alt.gate.friendly_congestion_label,
                    "is_accessible": alt.gate.is_accessible,
                    "is_alternative": True,
                }
            )
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="entrance",
                title=rec.headline,
                subtitle=rec.explanation,
                badge=f"{best.wait_display} (Simulated estimate)",
                items=card_items,
                cta_label="Open Entrances map",
                cta_path="/gates",
                is_simulated=True,
            ),
        )
    else:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="entrance",
                title=rec.headline,
                subtitle=rec.staff_guidance or rec.explanation,
                badge="Check Entrances",
                items=[],
                cta_label="View Entrances",
                cta_path="/gates",
                is_simulated=True,
            ),
        )

    return rec.model_dump(mode="json")


def _tool_get_queue_forecast(ctx: BuddyToolContext, args: GateForecastArgs) -> dict[str, Any]:
    forecast = gateflow_service.get_gate_forecast(ctx.db, ctx.venue.id, args.gate_id.strip())
    return forecast.model_dump(mode="json")


def _tool_get_shuttle_routes(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    shuttles = transport_service.list_venue_shuttles(ctx.db, ctx.venue.id)
    return shuttles.model_dump(mode="json")


def _tool_get_shuttle_availability(ctx: BuddyToolContext, args: ShuttleAvailabilityArgs) -> dict[str, Any]:
    need_acc = (
        args.require_accessible
        if args.require_accessible is not None
        else ctx.default_require_accessible
    )
    shuttles = transport_service.list_venue_shuttles(ctx.db, ctx.venue.id).shuttles
    available = [
        {
            "shuttle_id": s.id,
            "route_name": s.route_name,
            "pickup_location": s.pickup_location,
            "dropoff_location": s.dropoff_location,
            "departure_window": s.departure_window,
            "bay": s.bay,
            "seats_remaining": s.seats_remaining,
            "capacity": s.capacity,
            "is_accessible": s.is_accessible,
            "status": s.status,
            "is_bookable": s.is_bookable,
        }
        for s in shuttles
        if s.is_bookable
        and s.seats_remaining >= args.min_seats
        and (not need_acc or s.is_accessible)
    ]
    _upsert_card(
        ctx,
        BuddyRecommendationCardSchema(
            card_type="shuttles",
            title=f"Available Shuttles · {ctx.venue.name}",
            subtitle=f"{len(available)} bookable {'route' if len(available) == 1 else 'routes'} with {args.min_seats}+ seats",
            badge="Shuttle & Parking",
            items=available[:4],
            cta_label="Open Shuttle & Parking",
            cta_path="/shuttle-parking",
        ),
    )
    return {"venue_name": ctx.venue.name, "count": len(available), "shuttles": available}


def _tool_recommend_shuttle(ctx: BuddyToolContext, args: AccessibleOnlyArgs) -> dict[str, Any]:
    need_acc = (
        args.require_accessible
        if args.require_accessible is not None
        else ctx.default_require_accessible
    )
    ticket_id = _first_valid_ticket_id(ctx)
    recs = transport_service.get_transport_recommendations(
        ctx.db,
        venue_id=ctx.venue.id,
        ticket_id=ticket_id,
        require_accessible=need_acc,
        actor=ctx.actor,
    )
    items = []
    if recs.recommended_shuttle:
        s = recs.recommended_shuttle.shuttle
        items.append(
            {
                "shuttle_id": s.id,
                "route_name": s.route_name,
                "departure_window": s.departure_window,
                "bay": s.bay,
                "seats_remaining": s.seats_remaining,
                "is_accessible": s.is_accessible,
                "explanation": recs.recommended_shuttle.explanation,
                "recommended": True,
            }
        )
    for alt in recs.alternative_shuttles[:2]:
        items.append(
            {
                "shuttle_id": alt.shuttle.id,
                "route_name": alt.shuttle.route_name,
                "departure_window": alt.shuttle.departure_window,
                "seats_remaining": alt.shuttle.seats_remaining,
                "is_accessible": alt.shuttle.is_accessible,
            }
        )
    if items:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="shuttles",
                title="Recommended Shuttle Option",
                subtitle=items[0].get("explanation") or recs.shuttle_guidance,
                badge="GateFlow-aligned",
                items=items,
                cta_label="Reserve in Shuttle & Parking",
                cta_path="/shuttle-parking",
            ),
        )
    return {
        "shuttle_guidance": recs.shuttle_guidance,
        "recommended_gate_name": recs.gate_name,
        "recommended_shuttle": items[0] if items else None,
        "alternatives": items[1:],
        "visitor_has_valid_pass": recs.has_eligible_pass,
    }


def _tool_recommend_parking(ctx: BuddyToolContext, args: AccessibleOnlyArgs) -> dict[str, Any]:
    need_acc = (
        args.require_accessible
        if args.require_accessible is not None
        else ctx.default_require_accessible
    )
    ticket_id = _first_valid_ticket_id(ctx)
    recs = transport_service.get_transport_recommendations(
        ctx.db,
        venue_id=ctx.venue.id,
        ticket_id=ticket_id,
        require_accessible=need_acc,
        actor=ctx.actor,
    )
    parking_list = transport_service.list_venue_parking(ctx.db, ctx.venue.id)
    cards = []
    if recs.recommended_parking:
        p = recs.recommended_parking.parking
        cards.append(
            {
                "parking_id": p.id,
                "zone_name": p.zone_name,
                "bay_label": p.bay_label,
                "available_spaces": p.available_spaces,
                "total_spaces": p.total_spaces,
                "walking_time_mins": p.walking_time_mins,
                "operating_status": p.operating_status,
                "accessible_available_spaces": p.accessible_available_spaces,
                "explanation": recs.recommended_parking.explanation,
                "recommended": True,
            }
        )
    for alt in recs.alternative_parking[:2]:
        cards.append(
            {
                "parking_id": alt.parking.id,
                "zone_name": alt.parking.zone_name,
                "available_spaces": alt.parking.available_spaces,
                "walking_time_mins": alt.parking.walking_time_mins,
                "operating_status": alt.parking.operating_status,
            }
        )
    if cards:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="parking",
                title=f"Recommended Parking · {ctx.venue.name}",
                subtitle=recs.parking_guidance or "Simulated occupancy · Parking is informational only and cannot be reserved",
                badge="Smart Parking",
                items=cards,
                cta_label="Open Parking details",
                cta_path="/shuttle-parking",
                is_simulated=True,
            ),
        )
    return {
        "parking_guidance": recs.parking_guidance,
        "recommended_parking": cards[0] if cards else None,
        "alternatives": cards[1:],
        "occupancy_notice": parking_list.occupancy_notice,
    }


def _tool_get_my_shuttle_reservations(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    rows = transport_service.list_shuttle_reservations(ctx.db, ctx.actor, venue_id=ctx.venue.id)
    return {
        "venue_name": ctx.venue.name,
        "count": len(rows),
        "reservations": [
            {
                "reservation_id": r.id,
                "reservation_reference": r.reservation_reference,
                "route_name": r.route_name,
                "departure_window": r.departure_window,
                "seats_reserved": r.seats_reserved,
                "status": r.status,
                "can_cancel": r.can_cancel,
            }
            for r in rows
        ],
    }


def _sanitize_pass_dict(p: Any) -> dict[str, Any]:
    # Explicitly exclude raw qr_token or secrets from LLM context & cards
    return {
        "ticket_id": p.id,
        "pass_code": p.pass_code,
        "venue_id": p.venue_id,
        "venue_name": p.venue_name,
        "title": p.title,
        "tier": p.tier,
        "valid_zone": p.valid_zone,
        "status": p.status,
        "entry_status": p.entry_status,
        "is_currently_valid": p.is_currently_valid,
        "validity_status": p.validity_status,
        "eligibility_reason": p.eligibility_reason,
        "requires_accessible": p.requires_accessible,
        "permitted_gate_names": p.permitted_gate_names,
    }


def _tool_get_my_venue_passes(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    passes = ticket_service.list_tickets_for_actor(ctx.db, ctx.actor, venue_id=ctx.venue.id)
    safe_list = [_sanitize_pass_dict(p) for p in passes]
    _upsert_card(
        ctx,
        BuddyRecommendationCardSchema(
            card_type="passes",
            title=f"Digital Passes · {ctx.venue.name}",
            subtitle=f"{len(safe_list)} {'pass' if len(safe_list) == 1 else 'passes'} on your account",
            badge="My Passes",
            items=safe_list[:4],
            cta_label="Open My Passes",
            cta_path="/tickets",
        ),
    )
    return {"venue_name": ctx.venue.name, "passes": safe_list}


def _tool_check_venue_access(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    passes = ticket_service.list_tickets_for_actor(ctx.db, ctx.actor, venue_id=ctx.venue.id)
    active = [p for p in passes if p.is_currently_valid]
    expired = [p for p in passes if p.validity_status == "expired"]
    if active:
        guidance = "Your pass is valid for entrance recommendations and shuttle reservations."
    elif expired:
        guidance = (
            f"Your pass for {ctx.venue.name} has expired. "
            "You can obtain a fresh demonstration venue pass on My Passes or Shuttle & Parking."
        )
    else:
        guidance = f"No active pass found for {ctx.venue.name}. You can obtain a free demonstration pass on My Passes."

    return {
        "venue_id": ctx.venue.id,
        "venue_name": ctx.venue.name,
        "has_active_pass": len(active) > 0,
        "passes": [_sanitize_pass_dict(p) for p in active],
        "expired_passes": [_sanitize_pass_dict(p) for p in expired],
        "guidance": guidance,
    }


def _tool_get_security_and_bag_policy(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    policy = security_policy_data.get_venue_security_policy(ctx.venue.id)
    if policy is None:
        return {"ok": False, "error": f"No security policy found for {ctx.venue.name}."}

    _upsert_card(
        ctx,
        BuddyRecommendationCardSchema(
            card_type="security_policy",
            title=policy["policy_title"],
            subtitle=f"{policy['bag_size_limit']} · Demonstration policy",
            badge="Clear Bag Required" if policy["clear_bag_required"] else "Bag Guide",
            items=[
                {"label": "Permitted", "detail": "; ".join(policy["permitted_items"][:3])},
                {"label": "Prohibited", "detail": "; ".join(policy["prohibited_items"][:3])},
            ],
            cta_label="Open Pre-Entry Checklist",
            cta_path="/gates",
            is_simulated=True,
        ),
    )
    return {"ok": True, **policy}


def _tool_get_my_parking_pin(ctx: BuddyToolContext, _args: EmptyArgs) -> dict[str, Any]:
    if ctx.actor.role not in ("visitor", "admin"):
        return {
            "ok": False,
            "has_saved_pin": False,
            "message": "Saved car locations are available only to the owning visitor or venue admin account.",
        }
    pin = transport_service.get_my_parking_pin(ctx.db, ctx.venue.id, ctx.actor)
    if pin is None:
        return {
            "ok": True,
            "venue_id": ctx.venue.id,
            "venue_name": ctx.venue.name,
            "has_saved_pin": False,
            "message": f"You have not saved a parked car pin at {ctx.venue.name} yet. You can save one manually or with optional browser GPS on Shuttle & Parking.",
            "manage_path": "/shuttle-parking",
        }

    spot_parts = [p for p in [pin.floor_level, pin.zone_label, pin.slot_number] if p]
    spot_text = " · ".join(spot_parts) if spot_parts else "Manual area pin"
    _upsert_card(
        ctx,
        BuddyRecommendationCardSchema(
            card_type="parking_pin",
            title=f"Saved Car Pin · {pin.area_label}",
            subtitle=f"{spot_text}{' · GPS directions ready' if pin.has_gps_coordinates else ''}",
            badge="Find My Car",
            items=[
                {"label": "Area & Spot", "detail": f"{pin.area_label} ({spot_text})"},
                *(
                    [{"label": "Notes", "detail": pin.notes}]
                    if pin.notes
                    else []
                ),
            ],
            cta_label="Open in Shuttle & Parking",
            cta_path="/shuttle-parking",
            is_simulated=False,
        ),
    )
    return {
        "ok": True,
        "venue_id": ctx.venue.id,
        "venue_name": ctx.venue.name,
        "has_saved_pin": True,
        "pin": pin.model_dump(mode="json"),
        "directions_guidance": (
            f"Your car is parked at {pin.area_label} ({spot_text}). "
            + (f"GPS directions link: {pin.maps_url}" if pin.maps_url else "Follow exit signs toward this parking area.")
        ),
    }


def _tool_get_concession_availability(
    ctx: BuddyToolContext,
    args: ConcessionAvailabilityArgs,
) -> dict[str, Any]:
    vendors_resp = venue_service.list_venue_vendors(ctx.db, ctx.venue.id)
    target_vendors = vendors_resp.vendors
    if args.vendor_id:
        target_vendors = [v for v in target_vendors if v.id == args.vendor_id.strip()]

    q = (args.query or "").strip().lower()
    stock_items = []
    for vendor in target_vendors:
        menu = venue_service.get_vendor_menu(ctx.db, vendor.id)
        for item in menu.items:
            if q and q not in f"{item.name} {vendor.name} {item.category}".lower():
                continue
            stock_items.append(
                {
                    "menu_item_id": item.id,
                    "name": item.name,
                    "vendor_id": vendor.id,
                    "vendor_name": vendor.name,
                    "vendor_open": vendor.is_open,
                    "price_inr": float(item.price_inr),
                    "stock_quantity": int(item.stock_quantity),
                    "in_stock": bool(vendor.is_open and item.is_available and item.stock_quantity > 0),
                }
            )

    if stock_items:
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="concession_stock",
                title=f"Live Concession Stock · {ctx.venue.name}",
                subtitle="Cached in Redis with authoritative PostgreSQL verification at checkout",
                badge=f"{len(stock_items)} items",
                items=stock_items[:4],
                cta_label="Order in SeatServe",
                cta_path="/food",
                is_simulated=False,
            ),
        )
    return {
        "venue_id": ctx.venue.id,
        "venue_name": ctx.venue.name,
        "items": stock_items,
    }


# --- Tool Registry ---

TOOL_LABELS: dict[str, str] = {
    "get_venue_details": "Checked venue details",
    "get_venue_facilities": "Checked venue facilities",
    "get_venue_accessibility": "Checked venue accessibility options",
    "search_menu_items": "Searched SeatServe menus",
    "get_available_vendors": "Checked open kitchens",
    "get_delivery_locations": "Checked delivery spots",
    "get_my_orders": "Checked your food orders",
    "get_order_status": "Looked up order status",
    "prepare_food_order": "Prepared food order preview",
    "get_gate_conditions": "Checked GateFlow entrance queues",
    "recommend_entrance": "Found quickest eligible entrance",
    "get_queue_forecast": "Checked entrance queue forecast",
    "get_shuttle_routes": "Checked shuttle routes",
    "get_shuttle_availability": "Checked available shuttle seats",
    "recommend_shuttle": "Found best shuttle option",
    "recommend_parking": "Checked smart parking recommendations",
    "get_my_shuttle_reservations": "Checked your shuttle reservations",
    "prepare_shuttle_reservation": "Prepared shuttle reservation preview",
    "get_my_venue_passes": "Checked your digital passes",
    "check_venue_access": "Verified venue pass access",
    "get_security_and_bag_policy": "Checked pre-entry bag & security rules",
    "get_my_parking_pin": "Checked your saved car location",
    "get_concession_availability": "Checked live concession stock",
}

SYNC_TOOL_DISPATCH: dict[str, tuple[type[BaseModel], Any]] = {
    "get_venue_details": (EmptyArgs, _tool_get_venue_details),
    "get_venue_facilities": (EmptyArgs, _tool_get_venue_facilities),
    "get_venue_accessibility": (EmptyArgs, _tool_get_venue_accessibility),
    "search_menu_items": (SearchMenuItemsArgs, _tool_search_menu_items),
    "get_available_vendors": (EmptyArgs, _tool_get_available_vendors),
    "get_delivery_locations": (DeliveryLocationsArgs, _tool_get_delivery_locations),
    "get_my_orders": (MyOrdersArgs, _tool_get_my_orders),
    "get_order_status": (OrderStatusArgs, _tool_get_order_status),
    "get_gate_conditions": (EmptyArgs, _tool_get_gate_conditions),
    "recommend_entrance": (EntranceRecommendationArgs, _tool_recommend_entrance),
    "get_queue_forecast": (GateForecastArgs, _tool_get_queue_forecast),
    "get_shuttle_routes": (EmptyArgs, _tool_get_shuttle_routes),
    "get_shuttle_availability": (ShuttleAvailabilityArgs, _tool_get_shuttle_availability),
    "recommend_shuttle": (AccessibleOnlyArgs, _tool_recommend_shuttle),
    "recommend_parking": (AccessibleOnlyArgs, _tool_recommend_parking),
    "get_my_shuttle_reservations": (EmptyArgs, _tool_get_my_shuttle_reservations),
    "get_my_venue_passes": (EmptyArgs, _tool_get_my_venue_passes),
    "check_venue_access": (EmptyArgs, _tool_check_venue_access),
    "get_security_and_bag_policy": (EmptyArgs, _tool_get_security_and_bag_policy),
    "get_my_parking_pin": (EmptyArgs, _tool_get_my_parking_pin),
    "get_concession_availability": (ConcessionAvailabilityArgs, _tool_get_concession_availability),
}


def get_gemini_tool_declarations() -> list[types.FunctionDeclaration]:
    """Return Gemini FunctionDeclarations for all 20 allowlisted ARENA360 tools."""
    return [
        types.FunctionDeclaration(
            name="get_venue_details",
            description="Get core details, hours, event title, and service counts for the currently selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_venue_facilities",
            description="List dining kitchens, delivery zones (seats/cabanas/loungers/tables), shuttle bays, and parking zones at the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_venue_accessibility",
            description="List wheelchair-accessible entrances, step-free shuttle routes, and accessible parking bays at the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="search_menu_items",
            description="Search SeatServe food & drink menu items at the selected venue by keyword, dietary tag (e.g. vegetarian, vegan), category, vendor_id, or maximum price in INR.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "dietary": {"type": "string", "description": "e.g. vegetarian, vegan"},
                    "max_price_inr": {"type": "number"},
                    "category": {"type": "string"},
                    "vendor_id": {"type": "string"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="get_available_vendors",
            description="List food and drink vendors/kitchens at the selected venue with specialty, area, and prep times.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_delivery_locations",
            description="List valid SeatServe delivery spots (seats, tables, cabanas, loungers, or zones) at the selected venue.",
            parameters_json_schema={
                "type": "object",
                "properties": {"location_type": {"type": "string"}},
            },
        ),
        types.FunctionDeclaration(
            name="get_my_orders",
            description="List recent SeatServe food orders belonging strictly to the signed-in visitor at the selected venue.",
            parameters_json_schema={
                "type": "object",
                "properties": {"status_filter": {"type": "string"}},
            },
        ),
        types.FunctionDeclaration(
            name="get_order_status",
            description="Look up a specific order's status by order reference (e.g. A360-KAV-...) or order ID belonging to the signed-in visitor.",
            parameters_json_schema={
                "type": "object",
                "properties": {"order_reference_or_id": {"type": "string"}},
                "required": ["order_reference_or_id"],
            },
        ),
        types.FunctionDeclaration(
            name="prepare_food_order",
            description="Stage a pending food order preview (does NOT charge or submit yet; requires visitor Confirm click). Call search_menu_items and get_delivery_locations first to obtain valid IDs.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "menu_item_id": {"type": "string"},
                                "quantity": {"type": "integer"},
                            },
                            "required": ["menu_item_id", "quantity"],
                        },
                    },
                    "delivery_location_id": {"type": "string"},
                    "delivery_mode": {"type": "string", "enum": ["immediate", "scheduled"]},
                    "scheduled_at_iso": {"type": "string"},
                    "customer_note": {"type": "string"},
                },
                "required": ["items"],
            },
        ),
        types.FunctionDeclaration(
            name="get_gate_conditions",
            description="Get simulated queue lengths, estimated wait times, eligibility, and operating status for all entrances at the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="recommend_entrance",
            description="Compute the best eligible entrance gate using GateFlow (enforces ticket eligibility, accessibility, stale telemetry safety, and capacity).",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "require_accessible": {"type": "boolean"},
                    "party_size": {"type": "integer"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="get_queue_forecast",
            description="Get deterministic 5, 15, and 30-minute queue forecasts for a specific gate_id at the selected venue.",
            parameters_json_schema={
                "type": "object",
                "properties": {"gate_id": {"type": "string"}},
                "required": ["gate_id"],
            },
        ),
        types.FunctionDeclaration(
            name="get_shuttle_routes",
            description="List all shuttle routes and bay details at the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_shuttle_availability",
            description="Find currently bookable shuttle routes filtered by minimum required seats and optional wheelchair accessibility.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "min_seats": {"type": "integer"},
                    "require_accessible": {"type": "boolean"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="recommend_shuttle",
            description="Recommend the best shuttle aligned with the visitor's eligible GateFlow entrance and accessibility preferences.",
            parameters_json_schema={
                "type": "object",
                "properties": {"require_accessible": {"type": "boolean"}},
            },
        ),
        types.FunctionDeclaration(
            name="recommend_parking",
            description="Recommend the best parking zone near eligible entrances using simulated occupancy (informational only; parking cannot be reserved).",
            parameters_json_schema={
                "type": "object",
                "properties": {"require_accessible": {"type": "boolean"}},
            },
        ),
        types.FunctionDeclaration(
            name="get_my_shuttle_reservations",
            description="List shuttle reservations belonging to the signed-in visitor at the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="prepare_shuttle_reservation",
            description="Stage a pending shuttle seat reservation preview (does NOT submit yet; requires visitor Confirm click). Call get_shuttle_availability first.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "shuttle_id": {"type": "string"},
                    "seats_reserved": {"type": "integer"},
                    "requires_accessible": {"type": "boolean"},
                    "notes": {"type": "string"},
                },
                "required": ["shuttle_id", "seats_reserved"],
            },
        ),
        types.FunctionDeclaration(
            name="get_my_venue_passes",
            description="List digital passes held by the signed-in visitor for the selected venue (QR tokens omitted).",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="check_venue_access",
            description="Check whether the signed-in visitor has a valid active pass for the selected venue and which gates it permits.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_security_and_bag_policy",
            description="Get demonstration pre-entry security, bag-size, clear-bag, permitted/prohibited items, and screening guidance for the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_my_parking_pin",
            description="Get the signed-in visitor's own saved parked car pin (floor, zone, slot, notes, and saved GPS link if any) for the selected venue.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_concession_availability",
            description="Check current concession menu stock quantities and availability across kitchens at the selected venue.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "vendor_id": {"type": "string"},
                    "query": {"type": "string"},
                },
            },
        ),
    ]


async def execute_tool(
    tool_name: str,
    raw_args: dict[str, Any] | None,
    ctx: BuddyToolContext,
) -> dict[str, Any]:
    """Validate arguments and execute an allowlisted ARENA360 tool safely."""
    label = TOOL_LABELS.get(tool_name, f"Ran {tool_name}")
    cleaned_args = dict(raw_args or {})

    if tool_name == "prepare_food_order":
        try:
            parsed = PrepareFoodOrderArgs(**cleaned_args)
        except ValidationError as exc:
            ctx.tool_executions.append(
                BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="denied")
            )
            return {"ok": False, "error": f"Invalid order preparation arguments: {exc.errors()[0]['msg']}"}

        loc_id = parsed.delivery_location_id or ctx.default_delivery_location_id
        if not loc_id:
            locs = await asyncio.to_thread(
                lambda: venue_service.list_venue_delivery_locations(ctx.db, ctx.venue.id).delivery_locations
            )
            ctx.tool_executions.append(
                BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="unavailable")
            )
            return {
                "ok": False,
                "missing_field": "delivery_location_id",
                "message": "Please ask the visitor where they would like their food delivered.",
                "available_locations": [
                    {"id": loc.id, "short_label": loc.short_label, "type_label": loc.type_label}
                    for loc in locs[:6]
                ],
            }

        action_schema, err_msg = await buddy_action_service.prepare_food_order_action(
            db=ctx.db,
            actor=ctx.actor,
            venue=ctx.venue,
            items=[it.model_dump() for it in parsed.items],
            delivery_location_id=loc_id,
            delivery_mode=parsed.delivery_mode,
            scheduled_at_iso=parsed.scheduled_at_iso,
            customer_note=parsed.customer_note,
        )
        if action_schema is not None:
            ctx.pending_action = action_schema
            ctx.tool_executions.append(
                BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="ok")
            )
            return {
                "ok": True,
                "status": "pending_visitor_confirmation",
                "action_id": action_schema.action_id,
                "summary": action_schema.summary,
                "total_inr": action_schema.total_inr,
                "message": "Order preview prepared. Tell the visitor to review and click Confirm.",
            }

        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="unavailable")
        )
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="fallback_checkout",
                title="Complete Order in SeatServe",
                subtitle=err_msg or "Finish ordering directly in SeatServe.",
                badge="Action Link",
                items=[],
                cta_label="Open SeatServe Checkout",
                cta_path="/food",
            ),
        )
        return {"ok": False, "error": err_msg, "checkout_path": "/food"}

    if tool_name == "prepare_shuttle_reservation":
        try:
            parsed = PrepareShuttleReservationArgs(**cleaned_args)
        except ValidationError as exc:
            ctx.tool_executions.append(
                BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="denied")
            )
            return {"ok": False, "error": f"Invalid shuttle arguments: {exc.errors()[0]['msg']}"}

        need_acc = (
            parsed.requires_accessible
            if parsed.requires_accessible is not None
            else ctx.default_require_accessible
        )
        action_schema, err_msg = await buddy_action_service.prepare_shuttle_reservation_action(
            db=ctx.db,
            actor=ctx.actor,
            venue=ctx.venue,
            shuttle_id=parsed.shuttle_id,
            seats_reserved=parsed.seats_reserved,
            requires_accessible=need_acc,
            notes=parsed.notes,
        )
        if action_schema is not None:
            ctx.pending_action = action_schema
            ctx.tool_executions.append(
                BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="ok")
            )
            return {
                "ok": True,
                "status": "pending_visitor_confirmation",
                "action_id": action_schema.action_id,
                "summary": action_schema.summary,
                "message": "Shuttle reservation preview prepared. Tell the visitor to click Confirm.",
            }

        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="unavailable")
        )
        _upsert_card(
            ctx,
            BuddyRecommendationCardSchema(
                card_type="fallback_checkout",
                title="Reserve in Shuttle & Parking",
                subtitle=err_msg or "Complete shuttle booking on Shuttle & Parking.",
                badge="Transport",
                items=[],
                cta_label="Open Shuttle & Parking",
                cta_path="/shuttle-parking",
            ),
        )
        return {"ok": False, "error": err_msg, "shuttle_path": "/shuttle-parking"}

    spec = SYNC_TOOL_DISPATCH.get(tool_name)
    if spec is None:
        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="denied")
        )
        return {"ok": False, "error": f"Tool '{tool_name}' is not allowed."}

    arg_model, handler = spec
    try:
        validated_args = arg_model(**cleaned_args)
    except ValidationError as exc:
        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="denied")
        )
        return {"ok": False, "error": f"Invalid arguments: {exc.errors()[0]['msg']}"}

    try:
        result = await asyncio.to_thread(handler, ctx, validated_args)
        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="ok")
        )
        return result
    except HTTPException as exc:
        ctx.tool_executions.append(
            BuddyToolExecutionSummarySchema(tool_name=tool_name, label=label, status="denied")
        )
        return {"ok": False, "error": str(exc.detail), "status_code": exc.status_code}
