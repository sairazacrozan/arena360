from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import (
    Delivery,
    DeliveryLocation,
    DeliveryRunner,
    FoodOrder,
    MenuItem,
    OrderItem,
    Ticket,
    User,
    Vendor,
    Venue,
)
from app.schemas.arena import (
    AssignRunnerRequest,
    CheckoutResponse,
    CreateCheckoutRequest,
    CreateOrderRequest,
    DeliveryRunnerSchema,
    DeliveryStatusUpdateRequest,
    OrderDeliverySummarySchema,
    OrderDetailSchema,
    OrderItemDetailSchema,
    RunnerDeliveriesResponse,
    RunnerDeliveryDetailSchema,
    VendorOrderStatusUpdateRequest,
    VendorOrdersResponse,
)
from app.security import AuthenticatedUser
from app.services import realtime_service, redis_service

IST = timezone(timedelta(hours=5, minutes=30))

STATUS_METADATA = {
    "pending": ("Pending", "Your order has been received."),
    "accepted": ("Accepted", "The kitchen has accepted your order."),
    "preparing": ("Preparing", "The kitchen is preparing your food."),
    "ready": ("Ready for pickup", "Your order is ready for pickup!"),
    "on_the_way": ("Out for delivery", "Your food is on its way!"),
    "delivered": ("Delivered", "Delivered. Enjoy your meal!"),
    "cancelled": ("Cancelled", "This order has been cancelled."),
}

VENDOR_TRANSITIONS = {
    "pending": {"accepted"},
    "accepted": {"preparing"},
    "preparing": {"ready"},
}

RUNNER_TRANSITIONS = {
    "ready_for_pickup": {"en_route"},
    "en_route": {"delivered"},
}

CANCELLABLE_STATUSES = {"pending", "accepted"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_hhmm(value: str) -> tuple[int, int]:
    hour, minute = value.split(":")
    return int(hour), int(minute)


def _validate_scheduled_time(venue: Venue, scheduled_at: datetime | None) -> tuple[datetime, str]:
    if scheduled_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A scheduled delivery time is required for scheduled orders.",
        )
    if scheduled_at.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scheduled delivery time must include a timezone offset.",
        )

    scheduled_utc = scheduled_at.astimezone(timezone.utc)
    now_utc = _utc_now()
    if scheduled_utc <= now_utc + timedelta(minutes=4):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scheduled delivery time must be at least 5 minutes in the future.",
        )
    if scheduled_utc > now_utc + timedelta(days=2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scheduled delivery time must be within the next 48 hours.",
        )

    scheduled_ist = scheduled_utc.astimezone(IST)
    open_h, open_m = _parse_hhmm(venue.opens_at_ist)
    close_h, close_m = _parse_hhmm(venue.closes_at_ist)
    minutes_of_day = scheduled_ist.hour * 60 + scheduled_ist.minute
    open_minutes = open_h * 60 + open_m
    close_minutes = close_h * 60 + close_m

    if minutes_of_day < open_minutes or minutes_of_day > close_minutes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Scheduled time must fall within {venue.name} operating hours "
                f"({venue.opens_at_ist}–{venue.closes_at_ist} IST)."
            ),
        )

    label = f"{scheduled_ist.strftime('%d %b · %H:%M')} IST"
    return scheduled_utc, label


def _is_due_for_prep(order: FoodOrder) -> bool:
    if order.delivery_mode != "scheduled" or order.scheduled_at is None:
        return True
    if order.status in ("preparing", "ready", "on_the_way", "delivered", "cancelled"):
        return True
    return _as_utc(order.scheduled_at) <= _utc_now() + timedelta(minutes=20)


def _serialize_order(db: Session, order: FoodOrder) -> OrderDetailSchema:
    vendor = db.scalar(select(Vendor).where(Vendor.id == order.vendor_id))
    location = db.scalar(select(DeliveryLocation).where(DeliveryLocation.id == order.delivery_location_id))
    order_items = list(
        db.scalars(
            select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.id.asc())
        )
    )
    menu_ids = [oi.menu_item_id for oi in order_items]
    menu_map = (
        {
            m.id: m
            for m in db.scalars(select(MenuItem).where(MenuItem.id.in_(menu_ids)))
        }
        if menu_ids
        else {}
    )

    item_details = [
        OrderItemDetailSchema(
            menu_item_id=oi.menu_item_id,
            name=menu_map[oi.menu_item_id].name if oi.menu_item_id in menu_map else oi.menu_item_id,
            quantity=oi.quantity,
            unit_price_inr=oi.unit_price_inr,
            line_total_inr=(oi.unit_price_inr * oi.quantity),
        )
        for oi in order_items
    ]

    delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
    delivery_summary = None
    if delivery is not None:
        runner = (
            db.scalar(select(DeliveryRunner).where(DeliveryRunner.id == delivery.runner_id))
            if delivery.runner_id
            else None
        )
        delivery_summary = OrderDeliverySummarySchema(
            id=delivery.id,
            runner_id=delivery.runner_id,
            runner_name=runner.display_name if runner else None,
            status=delivery.status,
            estimated_walk_mins=delivery.estimated_walk_mins,
            assigned_at=delivery.assigned_at,
            delivered_at=delivery.delivered_at,
        )

    status_label, status_message = STATUS_METADATA.get(
        order.status, (order.status.title(), "Order update in progress.")
    )

    return OrderDetailSchema(
        id=order.id,
        order_reference=order.order_reference,
        checkout_reference=order.checkout_reference,
        venue_id=order.venue_id,
        user_id=order.user_id,
        vendor_id=order.vendor_id,
        vendor_name=vendor.name if vendor else order.vendor_id,
        vendor_area=vendor.area if vendor else "",
        delivery_location_id=order.delivery_location_id,
        delivery_location_label=location.label if location else order.delivery_location_id,
        delivery_location_short=location.short_label if location else order.delivery_location_id,
        delivery_location_type=location.type_label if location else "Spot",
        delivery_mode=order.delivery_mode,
        scheduled_for_label=order.scheduled_for_label,
        scheduled_at=order.scheduled_at,
        due_for_prep=_is_due_for_prep(order),
        status=order.status,
        status_label=status_label,
        status_message=status_message,
        can_cancel=order.status in CANCELLABLE_STATUSES,
        total_inr=order.total_inr,
        customer_note=order.customer_note,
        items=item_details,
        delivery=delivery_summary,
        accepted_at=order.accepted_at,
        preparing_at=order.preparing_at,
        ready_at=order.ready_at,
        out_for_delivery_at=order.out_for_delivery_at,
        delivered_at=order.delivered_at,
        cancelled_at=order.cancelled_at,
        created_at=order.created_at,
        is_demo=order.is_demo,
        is_simulated_payment=True,
    )


def _emit_order_event(
    event_type: str,
    order_detail: OrderDetailSchema,
    user_id: str,
    runner_id: str | None = None,
    previous_status: str | None = None,
) -> None:
    payload = {
        "order_id": order_detail.id,
        "order_reference": order_detail.order_reference,
        "checkout_reference": order_detail.checkout_reference,
        "venue_id": order_detail.venue_id,
        "vendor_id": order_detail.vendor_id,
        "vendor_name": order_detail.vendor_name,
        "status": order_detail.status,
        "previous_status": previous_status,
        "total_inr": float(order_detail.total_inr),
        "delivery_mode": order_detail.delivery_mode,
        "delivery_location_label": order_detail.delivery_location_label,
        "runner_id": runner_id or (order_detail.delivery.runner_id if order_detail.delivery else None),
    }
    realtime_service.sync_emit_event(
        event_type=event_type,
        venue_id=order_detail.venue_id,
        entity_id=order_detail.id,
        entity_type="order",
        source="seatserve",
        ws_payload=payload,
        target_user_id=user_id,
        target_vendor_id=order_detail.vendor_id,
        target_runner_id=payload["runner_id"],
    )


def _get_order_or_404(db: Session, order_id: str) -> FoodOrder:
    order = db.scalar(select(FoodOrder).where(FoodOrder.id == order_id))
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' was not found.",
        )
    return order


def _assert_visitor_venue_access(
    db: Session,
    venue: Venue,
    user: User | None,
    actor: AuthenticatedUser,
) -> None:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Visitor profile does not exist.",
        )
    if user.venue_id == venue.id:
        return
    if actor.role == "visitor":
        has_pass = (
            db.scalar(
                select(Ticket.id).where(
                    Ticket.user_id == actor.user_id,
                    Ticket.venue_id == venue.id,
                    Ticket.entry_status.in_(("unused", "used")),
                )
            )
            is not None
        )
        if has_pass:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Please get a venue pass for {venue.name} before placing SeatServe orders here.",
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Visitor profile does not belong to the selected venue.",
    )


def create_order(
    db: Session,
    payload: CreateOrderRequest,
    actor: AuthenticatedUser,
    header_idempotency_key: str | None = None,
) -> tuple[OrderDetailSchema, bool]:
    if actor.role not in ("visitor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only visitors or admins can place food orders.",
        )
    if actor.role == "visitor" and actor.actor_id != payload.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot place an order on behalf of another visitor.",
        )

    idem_key = (header_idempotency_key or payload.idempotency_key or "").strip() or None
    if idem_key:
        existing = db.scalar(
            select(FoodOrder).where(
                FoodOrder.user_id == payload.user_id,
                FoodOrder.idempotency_key == idem_key,
            )
        )
        if existing is not None:
            return _serialize_order(db, existing), False

    venue = db.scalar(select(Venue).where(Venue.id == payload.venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{payload.venue_id}' was not found.",
        )

    if actor.role == "admin" and actor.venue_id != venue.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators can only place orders within their assigned venue.",
        )

    user = db.scalar(select(User).where(User.id == payload.user_id))
    _assert_visitor_venue_access(db, venue, user, actor)

    vendor = db.scalar(select(Vendor).where(Vendor.id == payload.vendor_id))
    if vendor is None or vendor.venue_id != venue.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected kitchen does not belong to this venue.",
        )
    if not vendor.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{vendor.name} is currently closed.",
        )

    location = db.scalar(select(DeliveryLocation).where(DeliveryLocation.id == payload.delivery_location_id))
    if location is None or location.venue_id != venue.id or not location.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected delivery location is invalid or unavailable for this venue.",
        )

    # Aggregate requested quantities by menu_item_id
    qty_by_item: dict[str, int] = {}
    for line in payload.items:
        qty_by_item[line.menu_item_id] = qty_by_item.get(line.menu_item_id, 0) + line.quantity

    db_items = list(
        db.scalars(select(MenuItem).where(MenuItem.id.in_(list(qty_by_item.keys()))))
    )
    db_item_map = {item.id: item for item in db_items}

    total_inr = Decimal("0.00")
    validated_lines: list[tuple[MenuItem, int]] = []
    for item_id, qty in qty_by_item.items():
        menu_item = db_item_map.get(item_id)
        if menu_item is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item '{item_id}' does not exist.",
            )
        if menu_item.venue_id != venue.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item '{menu_item.name}' does not belong to {venue.name}.",
            )
        if menu_item.vendor_id != vendor.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="All items in one order must come from the same kitchen.",
            )
        if not menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{menu_item.name}' is currently unavailable.",
            )
        line_total = Decimal(menu_item.price_inr) * qty
        total_inr += line_total
        validated_lines.append((menu_item, qty))

    if payload.delivery_mode == "scheduled":
        scheduled_utc, scheduled_label = _validate_scheduled_time(venue, payload.scheduled_at)
    else:
        scheduled_utc = None
        scheduled_label = "Now"

    order_id = f"ord-{uuid.uuid4().hex[:10]}"
    venue_prefix = "".join(ch for ch in venue.id.upper() if ch.isalpha())[:3] or "VNU"
    order_ref = f"A360-{venue_prefix}-{uuid.uuid4().hex[:5].upper()}"

    order = FoodOrder(
        id=order_id,
        order_reference=order_ref,
        idempotency_key=idem_key,
        venue_id=venue.id,
        user_id=user.id,
        vendor_id=vendor.id,
        delivery_location_id=location.id,
        delivery_mode=payload.delivery_mode,
        scheduled_for_label=scheduled_label,
        scheduled_at=scheduled_utc,
        status="pending",
        total_inr=total_inr,
        customer_note=payload.customer_note.strip(),
        is_demo=True,
    )

    try:
        db.add(order)
        db.flush()
        for menu_item, qty in validated_lines:
            stock_res = db.execute(
                update(MenuItem)
                .where(
                    MenuItem.id == menu_item.id,
                    MenuItem.venue_id == venue.id,
                    MenuItem.is_available.is_(True),
                    MenuItem.stock_quantity >= qty,
                )
                .values(stock_quantity=MenuItem.stock_quantity - qty)
            )
            if stock_res.rowcount != 1:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"'{menu_item.name}' does not have enough stock remaining ({menu_item.stock_quantity} left).",
                )
            db.add(
                OrderItem(
                    venue_id=venue.id,
                    order_id=order.id,
                    menu_item_id=menu_item.id,
                    quantity=qty,
                    unit_price_inr=menu_item.price_inr,
                )
            )
        outbox = realtime_service.enqueue_outbox_event(
            db,
            event_type="menu.availability_changed",
            venue_id=venue.id,
            entity_id=vendor.id,
            entity_type="vendor",
            source="seatserve_inventory",
            payload={
                "venue_id": venue.id,
                "vendor_id": vendor.id,
                "reason": "order_created",
                "menu_item_ids": [m.id for m, _q in validated_lines],
            },
            broadcast_ws=True,
        )
        db.commit()
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        if idem_key:
            existing = db.scalar(
                select(FoodOrder).where(
                    FoodOrder.user_id == payload.user_id,
                    FoodOrder.idempotency_key == idem_key,
                )
            )
            if existing is not None:
                return _serialize_order(db, existing), False
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create order due to a conflicting record.",
        )

    db.refresh(order)
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue order access denied.")
    redis_service.sync_invalidate_concession_caches(venue.id, [vendor.id])
    realtime_service.flush_outbox_events(db, [outbox.event_id])
    detail = _serialize_order(db, order)
    _emit_order_event("order.created", detail, user_id=order.user_id)
    return detail, True


def _build_checkout_response(db: Session, orders: list[FoodOrder]) -> CheckoutResponse:
    serialized = [_serialize_order(db, order) for order in orders]
    combined_total = sum((Decimal(o.total_inr) for o in serialized), Decimal("0.00"))
    first = serialized[0]
    return CheckoutResponse(
        checkout_reference=first.checkout_reference or first.order_reference,
        venue_id=first.venue_id,
        user_id=first.user_id,
        delivery_location_id=first.delivery_location_id,
        delivery_mode=first.delivery_mode,
        scheduled_for_label=first.scheduled_for_label,
        combined_total_inr=combined_total,
        vendor_count=len(serialized),
        orders=serialized,
    )


def create_checkout(
    db: Session,
    payload: CreateCheckoutRequest,
    actor: AuthenticatedUser,
    header_idempotency_key: str | None = None,
) -> tuple[CheckoutResponse, bool]:
    if actor.role not in ("visitor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only visitors or admins can place food orders.",
        )
    if actor.role == "visitor" and actor.actor_id != payload.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot place an order on behalf of another visitor.",
        )

    idem_key = (header_idempotency_key or payload.idempotency_key or "").strip() or None
    if idem_key:
        existing_orders = list(
            db.scalars(
                select(FoodOrder)
                .where(
                    FoodOrder.user_id == payload.user_id,
                    FoodOrder.checkout_idempotency_key == idem_key,
                )
                .order_by(FoodOrder.created_at.asc(), FoodOrder.id.asc())
            )
        )
        if existing_orders:
            return _build_checkout_response(db, existing_orders), False

    venue = db.scalar(select(Venue).where(Venue.id == payload.venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{payload.venue_id}' was not found.",
        )

    if actor.role == "admin" and actor.venue_id != venue.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators can only place orders within their assigned venue.",
        )

    user = db.scalar(select(User).where(User.id == payload.user_id))
    _assert_visitor_venue_access(db, venue, user, actor)

    location = db.scalar(
        select(DeliveryLocation).where(DeliveryLocation.id == payload.delivery_location_id)
    )
    if location is None or location.venue_id != venue.id or not location.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected delivery location is invalid or unavailable for this venue.",
        )

    qty_by_item: dict[str, int] = {}
    for line in payload.items:
        qty_by_item[line.menu_item_id] = qty_by_item.get(line.menu_item_id, 0) + line.quantity

    db_items = list(
        db.scalars(select(MenuItem).where(MenuItem.id.in_(list(qty_by_item.keys()))))
    )
    db_item_map = {item.id: item for item in db_items}

    vendor_ids = list({item.vendor_id for item in db_items})
    vendor_map = (
        {v.id: v for v in db.scalars(select(Vendor).where(Vendor.id.in_(vendor_ids)))}
        if vendor_ids
        else {}
    )

    grouped_lines: dict[str, list[tuple[MenuItem, int]]] = {}
    for item_id, qty in qty_by_item.items():
        menu_item = db_item_map.get(item_id)
        if menu_item is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item '{item_id}' does not exist.",
            )
        if menu_item.venue_id != venue.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item '{menu_item.name}' does not belong to {venue.name}.",
            )
        if not menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{menu_item.name}' is currently unavailable.",
            )
        vendor = vendor_map.get(menu_item.vendor_id)
        if vendor is None or vendor.venue_id != venue.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more selected kitchens do not belong to this venue.",
            )
        if not vendor.is_open:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{vendor.name} is currently closed.",
            )
        grouped_lines.setdefault(vendor.id, []).append((menu_item, qty))

    if payload.delivery_mode == "scheduled":
        scheduled_utc, scheduled_label = _validate_scheduled_time(venue, payload.scheduled_at)
    else:
        scheduled_utc = None
        scheduled_label = "Now"

    venue_prefix = "".join(ch for ch in venue.id.upper() if ch.isalpha())[:3] or "VNU"
    checkout_ref = f"CHK-{venue_prefix}-{uuid.uuid4().hex[:5].upper()}"

    sorted_vendor_ids = sorted(
        grouped_lines.keys(),
        key=lambda vid: vendor_map[vid].name.lower(),
    )

    created_orders: list[FoodOrder] = []
    try:
        for vid in sorted_vendor_ids:
            lines = grouped_lines[vid]
            vendor_total = sum(
                (Decimal(item.price_inr) * qty for item, qty in lines),
                Decimal("0.00"),
            )
            order = FoodOrder(
                id=f"ord-{uuid.uuid4().hex[:10]}",
                order_reference=f"A360-{venue_prefix}-{uuid.uuid4().hex[:5].upper()}",
                checkout_reference=checkout_ref,
                idempotency_key=None,
                checkout_idempotency_key=idem_key,
                venue_id=venue.id,
                user_id=user.id,
                vendor_id=vid,
                delivery_location_id=location.id,
                delivery_mode=payload.delivery_mode,
                scheduled_for_label=scheduled_label,
                scheduled_at=scheduled_utc,
                status="pending",
                total_inr=vendor_total,
                customer_note=payload.customer_note.strip(),
                is_demo=True,
            )
            db.add(order)
            db.flush()
            for menu_item, qty in lines:
                stock_res = db.execute(
                    update(MenuItem)
                    .where(
                        MenuItem.id == menu_item.id,
                        MenuItem.venue_id == venue.id,
                        MenuItem.is_available.is_(True),
                        MenuItem.stock_quantity >= qty,
                    )
                    .values(stock_quantity=MenuItem.stock_quantity - qty)
                )
                if stock_res.rowcount != 1:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"'{menu_item.name}' does not have enough stock remaining ({menu_item.stock_quantity} left).",
                    )
                db.add(
                    OrderItem(
                        venue_id=venue.id,
                        order_id=order.id,
                        menu_item_id=menu_item.id,
                        quantity=qty,
                        unit_price_inr=menu_item.price_inr,
                    )
                )
            created_orders.append(order)
        outbox = realtime_service.enqueue_outbox_event(
            db,
            event_type="menu.availability_changed",
            venue_id=venue.id,
            entity_id=checkout_ref,
            entity_type="checkout",
            source="seatserve_inventory",
            payload={
                "venue_id": venue.id,
                "vendor_ids": sorted_vendor_ids,
                "reason": "checkout_created",
            },
            broadcast_ws=True,
        )
        db.commit()
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        if idem_key:
            existing_orders = list(
                db.scalars(
                    select(FoodOrder)
                    .where(
                        FoodOrder.user_id == payload.user_id,
                        FoodOrder.checkout_idempotency_key == idem_key,
                    )
                    .order_by(FoodOrder.created_at.asc(), FoodOrder.id.asc())
                )
            )
            if existing_orders:
                return _build_checkout_response(db, existing_orders), False
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not complete checkout due to a conflicting record.",
        )

    for order in created_orders:
        db.refresh(order)
    redis_service.sync_invalidate_concession_caches(venue.id, sorted_vendor_ids)
    realtime_service.flush_outbox_events(db, [outbox.event_id])
    checkout_resp = _build_checkout_response(db, created_orders)
    for order_model, order_detail in zip(created_orders, checkout_resp.orders):
        _emit_order_event("order.created", order_detail, user_id=order_model.user_id)
    return checkout_resp, True


def get_order_for_actor(db: Session, order_id: str, actor: AuthenticatedUser) -> OrderDetailSchema:
    order = _get_order_or_404(db, order_id)
    if actor.role == "visitor" and order.user_id != actor.actor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this order.")
    if actor.role == "vendor" and order.vendor_id != actor.actor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order belongs to a different kitchen.")
    if actor.role == "runner":
        delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
        if delivery is None or delivery.runner_id != actor.actor_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order is not assigned to this runner.")
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue order access denied.")
    return _serialize_order(db, order)


def list_orders_for_actor(
    db: Session,
    actor: AuthenticatedUser,
    venue_id: str | None = None,
    user_id: str | None = None,
) -> list[OrderDetailSchema]:
    stmt = select(FoodOrder)
    if venue_id:
        stmt = stmt.where(FoodOrder.venue_id == venue_id)

    if actor.role == "visitor":
        if user_id and user_id != actor.actor_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot view another visitor's orders.")
        stmt = stmt.where(FoodOrder.user_id == actor.actor_id)
    elif actor.role == "vendor":
        stmt = stmt.where(FoodOrder.vendor_id == actor.actor_id)
    elif actor.role == "runner":
        assigned_ids = list(
            db.scalars(select(Delivery.order_id).where(Delivery.runner_id == actor.actor_id))
        )
        if not assigned_ids:
            return []
        stmt = stmt.where(FoodOrder.id.in_(assigned_ids))
    elif actor.role == "admin":
        if venue_id and venue_id != actor.venue_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue order listing denied.")
        stmt = stmt.where(FoodOrder.venue_id == actor.venue_id)
        if user_id:
            stmt = stmt.where(FoodOrder.user_id == user_id)
    elif user_id:
        stmt = stmt.where(FoodOrder.user_id == user_id)

    orders = list(db.scalars(stmt.order_by(FoodOrder.created_at.desc())))
    return [_serialize_order(db, o) for o in orders]


def cancel_order(db: Session, order_id: str, actor: AuthenticatedUser) -> OrderDetailSchema:
    if actor.role not in ("visitor", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only visitors or admins can cancel orders.")

    order = _get_order_or_404(db, order_id)
    if actor.role == "visitor" and order.user_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only cancel your own orders.")
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue cancellation denied.")

    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order cannot be cancelled once kitchen preparation has started.",
        )

    prev_status = order.status
    order.status = "cancelled"
    order.cancelled_at = _utc_now()
    order_items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
    for oi in order_items:
        db.execute(
            update(MenuItem)
            .where(MenuItem.id == oi.menu_item_id, MenuItem.venue_id == order.venue_id)
            .values(stock_quantity=MenuItem.stock_quantity + oi.quantity)
        )
    inv_outbox = realtime_service.enqueue_outbox_event(
        db,
        event_type="menu.availability_changed",
        venue_id=order.venue_id,
        entity_id=order.vendor_id,
        entity_type="vendor",
        source="seatserve_inventory",
        payload={
            "venue_id": order.venue_id,
            "vendor_id": order.vendor_id,
            "reason": "order_cancelled",
            "order_id": order.id,
        },
        broadcast_ws=True,
    )
    db.commit()
    db.refresh(order)
    redis_service.sync_invalidate_concession_caches(order.venue_id, [order.vendor_id])
    realtime_service.flush_outbox_events(db, [inv_outbox.event_id])
    detail = _serialize_order(db, order)
    _emit_order_event(
        "order.status_changed",
        detail,
        user_id=order.user_id,
        previous_status=prev_status,
    )
    return detail


def list_vendor_orders(
    db: Session,
    vendor_id: str,
    actor: AuthenticatedUser,
    status_filter: str | None = None,
) -> VendorOrdersResponse:
    if actor.role not in ("vendor", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vendor or admin role required.")
    if actor.role == "vendor" and actor.actor_id != vendor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot view another kitchen's orders.")

    vendor = db.scalar(select(Vendor).where(Vendor.id == vendor_id))
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Vendor '{vendor_id}' was not found.")
    if actor.role == "admin" and vendor.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue vendor access denied.")

    stmt = select(FoodOrder).where(FoodOrder.vendor_id == vendor_id)
    if status_filter and status_filter != "all":
        stmt = stmt.where(FoodOrder.status == status_filter)

    orders = list(db.scalars(stmt.order_by(FoodOrder.created_at.desc())))
    serialized = [_serialize_order(db, o) for o in orders]

    immediate = [o for o in serialized if o.delivery_mode == "immediate"]
    scheduled = sorted(
        [o for o in serialized if o.delivery_mode == "scheduled"],
        key=lambda o: o.scheduled_at or o.created_at,
    )

    return VendorOrdersResponse(
        vendor_id=vendor.id,
        venue_id=vendor.venue_id,
        vendor_name=vendor.name,
        immediate_orders=immediate,
        scheduled_orders=scheduled,
    )


def update_vendor_order_status(
    db: Session,
    vendor_id: str,
    order_id: str,
    payload: VendorOrderStatusUpdateRequest,
    actor: AuthenticatedUser,
) -> OrderDetailSchema:
    if actor.role not in ("vendor", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vendor or admin role required.")
    if actor.role == "vendor" and actor.actor_id != vendor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another kitchen's order.")

    order = _get_order_or_404(db, order_id)
    if order.vendor_id != vendor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order does not belong to this kitchen.")
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue kitchen update denied.")

    allowed = VENDOR_TRANSITIONS.get(order.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot move order from '{order.status}' to '{payload.status}'.",
        )

    prev_status = order.status
    now = _utc_now()
    order.status = payload.status
    if payload.status == "accepted":
        order.accepted_at = now
    elif payload.status == "preparing":
        order.preparing_at = now
    elif payload.status == "ready":
        order.ready_at = now

    ready_outbox = None
    if payload.status == "ready":
        ready_outbox = realtime_service.enqueue_outbox_event(
            db,
            event_type="order.ready",
            venue_id=order.venue_id,
            entity_id=order.id,
            entity_type="order",
            source="seatserve",
            payload={
                "order_id": order.id,
                "order_reference": order.order_reference,
                "venue_id": order.venue_id,
                "vendor_id": order.vendor_id,
                "status": "ready",
            },
            target_user_id=order.user_id,
            target_vendor_id=order.vendor_id,
            broadcast_ws=True,
        )

    db.commit()
    db.refresh(order)
    if ready_outbox is not None:
        realtime_service.flush_outbox_events(db, [ready_outbox.event_id])
    detail = _serialize_order(db, order)
    _emit_order_event(
        "order.status_changed",
        detail,
        user_id=order.user_id,
        previous_status=prev_status,
    )
    return detail


def assign_runner_to_order(
    db: Session,
    order_id: str,
    payload: AssignRunnerRequest,
    actor: AuthenticatedUser,
) -> OrderDetailSchema:
    if actor.role not in ("vendor", "runner", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operational role required to assign a runner.")

    order = _get_order_or_404(db, order_id)
    if actor.role == "vendor" and order.vendor_id != actor.actor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot assign runner for another kitchen's order.")
    if actor.role == "runner" and payload.runner_id != actor.actor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Runners can only claim orders for themselves.")
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue runner assignment denied.")

    if order.status != "ready":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A runner can only be assigned once the order is ready for pickup.",
        )

    existing_delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
    if existing_delivery is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A delivery runner is already assigned to this order.",
        )

    runner = db.scalar(select(DeliveryRunner).where(DeliveryRunner.id == payload.runner_id))
    if runner is None or runner.venue_id != order.venue_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Delivery runner was not found at this venue.",
        )
    if runner.status == "offline":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{runner.display_name} is currently offline.",
        )

    delivery = Delivery(
        id=f"del-{uuid.uuid4().hex[:8]}",
        venue_id=order.venue_id,
        order_id=order.id,
        runner_id=runner.id,
        estimated_walk_mins=4,
        status="ready_for_pickup",
        assigned_at=_utc_now(),
        is_demo=True,
    )
    runner.status = "delivering"

    assign_outbox = realtime_service.enqueue_outbox_event(
        db,
        event_type="runner.assigned",
        venue_id=order.venue_id,
        entity_id=order.id,
        entity_type="delivery",
        source="seatserve",
        payload={
            "order_id": order.id,
            "order_reference": order.order_reference,
            "venue_id": order.venue_id,
            "vendor_id": order.vendor_id,
            "runner_id": runner.id,
            "delivery_id": delivery.id,
            "status": order.status,
        },
        target_user_id=order.user_id,
        target_vendor_id=order.vendor_id,
        target_runner_id=runner.id,
        broadcast_ws=True,
    )

    try:
        db.add(delivery)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Runner assignment conflicted with an existing delivery.",
        )

    db.refresh(order)
    realtime_service.flush_outbox_events(db, [assign_outbox.event_id])
    if actor.role == "admin" and order.venue_id != actor.venue_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-venue order access denied.")
    detail = _serialize_order(db, order)
    _emit_order_event(
        "order.status_changed",
        detail,
        user_id=order.user_id,
        runner_id=runner.id,
        previous_status=order.status,
    )
    return detail


def _serialize_runner_delivery(db: Session, delivery: Delivery, runner_name: str | None) -> RunnerDeliveryDetailSchema:
    order = db.scalar(select(FoodOrder).where(FoodOrder.id == delivery.order_id))
    vendor = db.scalar(select(Vendor).where(Vendor.id == order.vendor_id)) if order else None
    location = db.scalar(select(DeliveryLocation).where(DeliveryLocation.id == order.delivery_location_id)) if order else None
    order_items = (
        list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
        if order
        else []
    )
    menu_ids = [oi.menu_item_id for oi in order_items]
    menu_map = (
        {m.id: m.name for m in db.scalars(select(MenuItem).where(MenuItem.id.in_(menu_ids)))}
        if menu_ids
        else {}
    )
    items_summary = ", ".join(
        f"{oi.quantity}x {menu_map.get(oi.menu_item_id, oi.menu_item_id)}"
        for oi in order_items
    )

    label_map = {
        "ready_for_pickup": "Ready for pickup",
        "en_route": "Out for delivery",
        "delivered": "Delivered",
    }

    return RunnerDeliveryDetailSchema(
        id=delivery.id,
        venue_id=delivery.venue_id,
        order_id=delivery.order_id,
        order_reference=order.order_reference if order else delivery.order_id,
        runner_id=delivery.runner_id,
        runner_name=runner_name,
        status=delivery.status,
        status_label=label_map.get(delivery.status, delivery.status),
        estimated_walk_mins=delivery.estimated_walk_mins,
        pickup_vendor_name=vendor.name if vendor else "",
        pickup_area=vendor.area if vendor else "",
        dropoff_label=location.label if location else "",
        dropoff_short=location.short_label if location else "",
        dropoff_type=location.type_label if location else "Spot",
        items_summary=items_summary or "Sample order items",
        total_inr=order.total_inr if order else Decimal("0.00"),
        assigned_at=delivery.assigned_at,
        delivered_at=delivery.delivered_at,
        is_demo=delivery.is_demo,
    )


def list_runner_deliveries(
    db: Session,
    runner_id: str,
    actor: AuthenticatedUser,
) -> RunnerDeliveriesResponse:
    if actor.role not in ("runner", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Runner or admin role required.")
    if actor.role == "runner" and actor.actor_id != runner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot view another runner's deliveries.")

    runner = db.scalar(select(DeliveryRunner).where(DeliveryRunner.id == runner_id))
    if runner is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Runner '{runner_id}' was not found.")

    deliveries = list(
        db.scalars(
            select(Delivery)
            .where(Delivery.runner_id == runner_id)
            .order_by(Delivery.assigned_at.desc())
        )
    )
    serialized = [_serialize_runner_delivery(db, d, runner.display_name) for d in deliveries]
    active = [d for d in serialized if d.status != "delivered"]
    completed = [d for d in serialized if d.status == "delivered"]

    return RunnerDeliveriesResponse(
        runner=DeliveryRunnerSchema.model_validate(runner),
        active_deliveries=active,
        completed_deliveries=completed,
    )


def update_delivery_status(
    db: Session,
    delivery_id: str,
    payload: DeliveryStatusUpdateRequest,
    actor: AuthenticatedUser,
) -> RunnerDeliveryDetailSchema:
    if actor.role not in ("runner", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Runner or admin role required.")

    delivery = db.scalar(select(Delivery).where(Delivery.id == delivery_id))
    if delivery is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Delivery '{delivery_id}' was not found.")

    if actor.role == "runner" and delivery.runner_id != actor.actor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot update another runner's delivery.")

    allowed = RUNNER_TRANSITIONS.get(delivery.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot move delivery from '{delivery.status}' to '{payload.status}'.",
        )

    order = _get_order_or_404(db, delivery.order_id)
    now = _utc_now()
    delivery.status = payload.status

    if payload.status == "en_route":
        if order.status != "ready":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order must be ready for pickup before collecting.",
            )
        order.status = "on_the_way"
        order.out_for_delivery_at = now
    elif payload.status == "delivered":
        order.status = "delivered"
        order.delivered_at = now
        delivery.delivered_at = now

    db.flush()

    runner = (
        db.scalar(select(DeliveryRunner).where(DeliveryRunner.id == delivery.runner_id))
        if delivery.runner_id
        else None
    )
    if runner is not None and payload.status == "delivered":
        remaining_active = db.scalar(
            select(Delivery.id).where(
                Delivery.runner_id == runner.id,
                Delivery.status != "delivered",
            )
        )
        if remaining_active is None:
            runner.status = "available"

    db.commit()
    db.refresh(delivery)
    db.refresh(order)
    order_detail = _serialize_order(db, order)
    _emit_order_event(
        "order.status_changed",
        order_detail,
        user_id=order.user_id,
        runner_id=delivery.runner_id,
        previous_status="ready" if payload.status == "en_route" else "on_the_way",
    )
    return _serialize_runner_delivery(db, delivery, runner.display_name if runner else None)
