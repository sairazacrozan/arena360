from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ShuttleDetailSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    route_name: str
    pickup_location: str
    dropoff_location: str
    nearest_gate_id: str | None
    nearest_gate_name: str | None = None
    departure_window: str
    departure_at: datetime | None
    estimated_arrival_at: datetime | None
    departure_ist_label: str
    arrival_ist_label: str | None = None
    bay: str
    capacity: int
    seats_remaining: int
    reserved_seats: int
    duration_mins: int
    is_accessible: bool
    accessibility_detail: str
    status: str
    is_bookable: bool
    unavailable_reason: str | None = None
    is_demo: bool
    updated_at: datetime


class VenueShuttlesResponse(BaseModel):
    venue_id: str
    venue_name: str
    shuttles: list[ShuttleDetailSchema]
    notice: str


class ParkingDetailSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    zone_name: str
    bay_label: str
    total_spaces: int
    occupied_spaces: int
    available_spaces: int
    occupancy_percent: int
    accessible_total_spaces: int
    accessible_occupied_spaces: int
    accessible_available_spaces: int
    nearest_gate_id: str | None
    nearest_gate_name: str | None = None
    distance_meters: int
    walking_time_mins: int
    operating_status: str
    walk_note: str
    exit_route: str
    is_sample_user_pin: bool
    is_stale: bool
    is_demo: bool
    is_reservable: bool = False
    updated_at: datetime


class VenueParkingResponse(BaseModel):
    venue_id: str
    venue_name: str
    parking_locations: list[ParkingDetailSchema]
    occupancy_notice: str


class CreateShuttleReservationRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    shuttle_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    seats_reserved: int = Field(default=1, ge=1, le=6)
    requires_accessible: bool = False
    notes: str = Field(default="", max_length=240)
    idempotency_key: str | None = Field(default=None, max_length=128)


class ShuttleReservationSchema(BaseModel):
    id: str
    reservation_reference: str
    venue_id: str
    venue_name: str
    shuttle_id: str
    user_id: str
    user_display_name: str
    route_name: str
    pickup_location: str
    dropoff_location: str
    bay: str
    departure_window: str
    departure_at: datetime | None
    estimated_arrival_at: datetime | None
    departure_ist_label: str
    seats_reserved: int
    requires_accessible: bool
    is_shuttle_accessible: bool
    notes: str
    status: str
    can_cancel: bool
    status_message: str
    cancelled_at: datetime | None
    created_at: datetime
    is_demo: bool


class ShuttleScoreBreakdownSchema(BaseModel):
    travel_duration_component: float
    gate_alignment_component: float
    departure_wait_component: float
    seat_availability_component: float
    total_score: float


class RecommendedShuttleOptionSchema(BaseModel):
    shuttle: ShuttleDetailSchema
    score: float
    breakdown: ShuttleScoreBreakdownSchema
    explanation: str


class ParkingScoreBreakdownSchema(BaseModel):
    walking_time_component: float
    gate_alignment_component: float
    occupancy_component: float
    total_score: float


class RecommendedParkingOptionSchema(BaseModel):
    parking: ParkingDetailSchema
    score: float
    breakdown: ParkingScoreBreakdownSchema
    explanation: str


class TransportRecommendationsResponse(BaseModel):
    venue_id: str
    venue_name: str
    evaluated_at: datetime
    gate_id: str | None
    gate_name: str | None
    gate_wait_minutes: float | None
    gate_congestion_level: str | None
    ticket_id: str | None
    has_eligible_pass: bool = False
    eligibility_message: str | None = None
    require_accessible: bool
    recommended_shuttle: RecommendedShuttleOptionSchema | None
    alternative_shuttles: list[RecommendedShuttleOptionSchema]
    shuttle_guidance: str
    recommended_parking: RecommendedParkingOptionSchema | None
    alternative_parking: list[RecommendedParkingOptionSchema]
    parking_guidance: str
    is_parking_reservable: bool = False
    weights_used: dict[str, dict[str, float]]
    telemetry_notice: str


class AdminShuttleUpdateRequest(BaseModel):
    status: str | None = Field(
        default=None,
        pattern=r"^(Available|Filling Fast|Full|Departed|Cancelled|Unavailable)$",
    )
    departure_window: str | None = Field(default=None, min_length=2, max_length=80)
    departure_at: datetime | None = None
    estimated_arrival_at: datetime | None = None
    bay: str | None = Field(default=None, min_length=2, max_length=80)
    pickup_location: str | None = Field(default=None, min_length=2, max_length=140)
    dropoff_location: str | None = Field(default=None, min_length=2, max_length=140)
    seats_remaining: int | None = Field(default=None, ge=0, le=500)
    is_accessible: bool | None = None


class AdminParkingUpdateRequest(BaseModel):
    occupied_spaces: int | None = Field(default=None, ge=0, le=5000)
    accessible_occupied_spaces: int | None = Field(default=None, ge=0, le=1000)
    operating_status: str | None = Field(
        default=None,
        pattern=r"^(Open|Filling Fast|Full|Closed)$",
    )
    walking_time_mins: int | None = Field(default=None, ge=0, le=60)
    walk_note: str | None = Field(default=None, min_length=2, max_length=160)


class AdminTransportOverviewResponse(BaseModel):
    venue_id: str
    venue_name: str
    shuttles: list[ShuttleDetailSchema]
    parking_locations: list[ParkingDetailSchema]
    reservations: list[ShuttleReservationSchema]
    total_active_reservations: int
    total_reserved_seats: int
    total_parking_available: int
    total_parking_capacity: int
    telemetry_notice: str


class ParkingPinUpsertRequest(BaseModel):
    parking_location_id: str | None = Field(default=None, max_length=64)
    area_label: str = Field(..., min_length=2, max_length=140)
    floor_level: str = Field(default="", max_length=48)
    zone_label: str = Field(default="", max_length=64)
    slot_number: str = Field(default="", max_length=48)
    notes: str = Field(default="", max_length=280)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    gps_accuracy_meters: float | None = Field(default=None, ge=0.0, le=50000.0)
    location_source: Literal["manual", "browser_gps"] = "manual"

    @model_validator(mode="after")
    def _validate_coordinates_pair(self):
        has_lat = self.latitude is not None
        has_lng = self.longitude is not None
        if has_lat != has_lng:
            raise ValueError("Both latitude and longitude are required when saving GPS coordinates.")
        if self.location_source == "browser_gps" and not (has_lat and has_lng):
            raise ValueError("Browser GPS source requires valid latitude and longitude coordinates.")
        return self


class ParkingPinSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    user_id: str
    parking_location_id: str | None = None
    area_label: str
    floor_level: str
    zone_label: str
    slot_number: str
    notes: str
    latitude: float | None = None
    longitude: float | None = None
    gps_accuracy_meters: float | None = None
    location_source: str
    has_gps_coordinates: bool
    maps_url: str | None = None
    is_reservation: bool = False
    pin_notice: str = "Personal saved parking pin (not a parking space reservation)."
    created_at: datetime
    updated_at: datetime
