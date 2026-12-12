from fastapi import APIRouter, Depends, Header, Path, Query, Response, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.arena import (
    AssignRunnerRequest,
    CheckoutResponse,
    CreateCheckoutRequest,
    CreateOrderRequest,
    DeliveryStatusUpdateRequest,
    OrderDetailSchema,
    RunnerDeliveriesResponse,
    RunnerDeliveryDetailSchema,
    VendorOrderStatusUpdateRequest,
    VendorOrdersResponse,
)
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import order_service

router = APIRouter(prefix="/api", tags=["seatserve-orders"])


@router.post("/checkouts", response_model=CheckoutResponse)
def create_checkout(
    payload: CreateCheckoutRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> CheckoutResponse:
    checkout, created = order_service.create_checkout(db, payload, actor, idempotency_key)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return checkout


@router.post("/orders", response_model=OrderDetailSchema)
def create_order(
    payload: CreateOrderRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> OrderDetailSchema:
    order, created = order_service.create_order(db, payload, actor, idempotency_key)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return order


@router.get("/orders", response_model=list[OrderDetailSchema])
def list_orders(
    venue_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    user_id: str | None = Query(default=None, min_length=2, max_length=64),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> list[OrderDetailSchema]:
    return order_service.list_orders_for_actor(db, actor, venue_id=venue_id, user_id=user_id)


@router.get("/orders/{order_id}", response_model=OrderDetailSchema)
def get_order(
    order_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> OrderDetailSchema:
    return order_service.get_order_for_actor(db, order_id, actor)


@router.post("/orders/{order_id}/cancel", response_model=OrderDetailSchema)
def cancel_order(
    order_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> OrderDetailSchema:
    return order_service.cancel_order(db, order_id, actor)


@router.get("/vendors/{vendor_id}/orders", response_model=VendorOrdersResponse)
def get_vendor_orders(
    vendor_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    status_filter: str | None = Query(default=None, alias="status"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> VendorOrdersResponse:
    return order_service.list_vendor_orders(db, vendor_id, actor, status_filter=status_filter)


@router.patch("/vendors/{vendor_id}/orders/{order_id}/status", response_model=OrderDetailSchema)
def update_vendor_order_status(
    payload: VendorOrderStatusUpdateRequest,
    vendor_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    order_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> OrderDetailSchema:
    return order_service.update_vendor_order_status(db, vendor_id, order_id, payload, actor)


@router.post("/orders/{order_id}/assign-runner", response_model=OrderDetailSchema)
def assign_runner(
    payload: AssignRunnerRequest,
    order_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> OrderDetailSchema:
    return order_service.assign_runner_to_order(db, order_id, payload, actor)


@router.get("/runners/{runner_id}/deliveries", response_model=RunnerDeliveriesResponse)
def get_runner_deliveries(
    runner_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> RunnerDeliveriesResponse:
    return order_service.list_runner_deliveries(db, runner_id, actor)


@router.patch("/deliveries/{delivery_id}/status", response_model=RunnerDeliveryDetailSchema)
def update_delivery_status(
    payload: DeliveryStatusUpdateRequest,
    delivery_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> RunnerDeliveryDetailSchema:
    return order_service.update_delivery_status(db, delivery_id, payload, actor)
