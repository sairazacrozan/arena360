from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class VenueSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    venue_type: str
    type_label: str
    name: str
    city: str
    event_title: str
    event_subtitle: str
    hours_display: str
    opens_at_ist: str
    closes_at_ist: str
    countdown_label: str
    time_saved_food_mins: int
    time_saved_gate_mins: int
    is_demo: bool


class EntranceGateSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    name: str
    short_name: str
    zone: str
    operating_status: str
    queue_length: int
    wait_minutes: int
    processing_rate_per_min: int
    open_counters: int
    total_counters: int
    is_accessible: bool
    accessibility_detail: str
    directions: str
    map_x: int
    map_y: int
    is_recommended: bool
    is_eligible: bool = True
    is_demo: bool


class MenuItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    vendor_id: str
    name: str
    category: str
    price_inr: Decimal
    prep_time_mins: int
    dietary_label: str
    image_key: str
    description: str
    is_available: bool
    stock_quantity: int = 40
    is_demo: bool


class VendorSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    name: str
    specialty: str
    area: str
    avg_prep_mins: int
    queue_wait_mins: int
    is_open: bool
    is_demo: bool


class DeliveryLocationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    location_type: str
    type_label: str
    label: str
    short_label: str
    runner_note: str
    qr_code_ref: str
    is_active: bool
    is_demo: bool


class TicketSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pass_code: str
    title: str
    subtitle: str
    tier: str
    holder_name: str
    valid_zone: str
    date_display: str
    location_meta: str
    status: str
    is_demo: bool


class ShuttleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    route_name: str
    departure_window: str
    bay: str
    capacity: int
    seats_remaining: int
    duration_mins: int
    status: str
    is_demo: bool


class ParkingLocationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    zone_name: str
    bay_label: str
    walk_note: str
    exit_route: str
    occupancy_percent: int
    is_sample_user_pin: bool
    is_demo: bool


class CongestionAlertSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    gate_id: str | None
    title: str
    severity: str
    detail: str
    timestamp_label: str
    is_active: bool
    is_demo: bool


class DeliveryRunnerSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    display_name: str
    status: str
    is_demo: bool


class VenueDetailSchema(VenueSummarySchema):
    visitor_id: str
    visitor_name: str
    visitor_tier: str
    gates: list[EntranceGateSchema]
    vendors: list[VendorSchema]
    delivery_locations: list[DeliveryLocationSchema]
    tickets: list[TicketSummarySchema]
    shuttles: list[ShuttleSchema]
    parking_locations: list[ParkingLocationSchema]
    alerts: list[CongestionAlertSchema]
    runners: list[DeliveryRunnerSchema] = []


class VenueGatesResponse(BaseModel):
    venue_id: str
    recommended_gate_id: str | None
    accessible_gate_id: str | None
    gates: list[EntranceGateSchema]
    is_demo: bool = True


class VenueVendorsResponse(BaseModel):
    venue_id: str
    vendors: list[VendorSchema]
    is_demo: bool = True


class VenueDeliveryLocationsResponse(BaseModel):
    venue_id: str
    delivery_locations: list[DeliveryLocationSchema]
    is_demo: bool = True


class VenueRunnersResponse(BaseModel):
    venue_id: str
    runners: list[DeliveryRunnerSchema]
    is_demo: bool = True


class VendorMenuResponse(BaseModel):
    vendor_id: str
    venue_id: str
    vendor_name: str
    avg_prep_mins: int
    items: list[MenuItemSchema]
    cache_ttl_seconds: int = 20
    is_demo: bool = True


class MenuItemAvailabilityUpdateRequest(BaseModel):
    is_available: bool | None = None
    stock_quantity: int | None = Field(default=None, ge=0, le=500)


class SecurityChecklistItemSchema(BaseModel):
    id: str
    label: str


class VenueSecurityPolicySchema(BaseModel):
    venue_id: str
    venue_name: str
    policy_title: str
    bag_size_limit: str
    clear_bag_required: bool
    clear_bag_note: str
    permitted_items: list[str]
    prohibited_items: list[str]
    screening_steps: list[str]
    digital_ticket_readiness: list[str]
    checklist_items: list[SecurityChecklistItemSchema]
    is_demo_policy: bool = True
    notice: str


# ---- Milestone 3: SeatServe Order & Delivery Schemas ----

class CreateOrderItemRequest(BaseModel):
    menu_item_id: str = Field(..., min_length=2, max_length=64)
    quantity: int = Field(..., ge=1, le=20)


class CreateOrderRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64)
    user_id: str = Field(..., min_length=2, max_length=64)
    vendor_id: str = Field(..., min_length=2, max_length=64)
    delivery_location_id: str = Field(..., min_length=2, max_length=64)
    delivery_mode: Literal["immediate", "scheduled"] = "immediate"
    scheduled_at: datetime | None = None
    customer_note: str = Field(default="", max_length=255)
    idempotency_key: str | None = Field(default=None, max_length=80)
    items: list[CreateOrderItemRequest] = Field(..., min_length=1, max_length=25)


class CreateCheckoutRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64)
    user_id: str = Field(..., min_length=2, max_length=64)
    delivery_location_id: str = Field(..., min_length=2, max_length=64)
    delivery_mode: Literal["immediate", "scheduled"] = "immediate"
    scheduled_at: datetime | None = None
    customer_note: str = Field(default="", max_length=255)
    idempotency_key: str | None = Field(default=None, max_length=80)
    items: list[CreateOrderItemRequest] = Field(..., min_length=1, max_length=50)


class VendorOrderStatusUpdateRequest(BaseModel):
    status: Literal["accepted", "preparing", "ready"]


class AssignRunnerRequest(BaseModel):
    runner_id: str = Field(..., min_length=2, max_length=64)


class DeliveryStatusUpdateRequest(BaseModel):
    status: Literal["en_route", "delivered"]


class OrderItemDetailSchema(BaseModel):
    menu_item_id: str
    name: str
    quantity: int
    unit_price_inr: Decimal
    line_total_inr: Decimal


class OrderDeliverySummarySchema(BaseModel):
    id: str
    runner_id: str | None
    runner_name: str | None
    status: str
    estimated_walk_mins: int
    assigned_at: datetime
    delivered_at: datetime | None


class OrderDetailSchema(BaseModel):
    id: str
    order_reference: str
    checkout_reference: str | None = None
    venue_id: str
    user_id: str
    vendor_id: str
    vendor_name: str
    vendor_area: str
    delivery_location_id: str
    delivery_location_label: str
    delivery_location_short: str
    delivery_location_type: str
    delivery_mode: str
    scheduled_for_label: str
    scheduled_at: datetime | None
    due_for_prep: bool
    status: str
    status_label: str
    status_message: str
    can_cancel: bool
    total_inr: Decimal
    customer_note: str
    items: list[OrderItemDetailSchema]
    delivery: OrderDeliverySummarySchema | None
    accepted_at: datetime | None
    preparing_at: datetime | None
    ready_at: datetime | None
    out_for_delivery_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    is_demo: bool = True
    is_simulated_payment: bool = True


class CheckoutResponse(BaseModel):
    checkout_reference: str
    venue_id: str
    user_id: str
    delivery_location_id: str
    delivery_mode: str
    scheduled_for_label: str
    combined_total_inr: Decimal
    vendor_count: int
    orders: list[OrderDetailSchema]
    is_demo: bool = True
    is_simulated_payment: bool = True


class VendorOrdersResponse(BaseModel):
    vendor_id: str
    venue_id: str
    vendor_name: str
    immediate_orders: list[OrderDetailSchema]
    scheduled_orders: list[OrderDetailSchema]
    is_demo: bool = True


class RunnerDeliveryDetailSchema(BaseModel):
    id: str
    venue_id: str
    order_id: str
    order_reference: str
    runner_id: str | None
    runner_name: str | None
    status: str
    status_label: str
    estimated_walk_mins: int
    pickup_vendor_name: str
    pickup_area: str
    dropoff_label: str
    dropoff_short: str
    dropoff_type: str
    items_summary: str
    total_inr: Decimal
    assigned_at: datetime
    delivered_at: datetime | None
    is_demo: bool = True


class RunnerDeliveriesResponse(BaseModel):
    runner: DeliveryRunnerSchema
    active_deliveries: list[RunnerDeliveryDetailSchema]
    completed_deliveries: list[RunnerDeliveryDetailSchema]
    is_demo: bool = True
