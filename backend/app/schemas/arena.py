from decimal import Decimal
from pydantic import BaseModel, ConfigDict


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


class VenueDetailSchema(VenueSummarySchema):
    visitor_name: str
    visitor_tier: str
    gates: list[EntranceGateSchema]
    vendors: list[VendorSchema]
    delivery_locations: list[DeliveryLocationSchema]
    tickets: list[TicketSummarySchema]
    shuttles: list[ShuttleSchema]
    parking_locations: list[ParkingLocationSchema]
    alerts: list[CongestionAlertSchema]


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


class VendorMenuResponse(BaseModel):
    vendor_id: str
    venue_id: str
    vendor_name: str
    avg_prep_mins: int
    items: list[MenuItemSchema]
    is_demo: bool = True
