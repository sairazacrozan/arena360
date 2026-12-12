from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class GateForecastHorizonSchema(BaseModel):
    horizon_minutes: int
    predicted_queue_length: int
    predicted_wait_minutes: float | None
    predicted_congestion: str
    confidence: str


class GateScoreBreakdownSchema(BaseModel):
    wait_component: float
    walk_component: float
    forecast_component: float
    capacity_component: float
    total_score: float


class GateFlowGateStatusSchema(BaseModel):
    id: str
    venue_id: str
    name: str
    short_name: str
    zone: str
    operating_status: str
    is_available: bool
    queue_length: int
    active_allocations: int
    effective_queue_length: int
    queue_capacity: int
    utilization_percent: float
    open_counters: int
    total_counters: int
    processing_rate_per_counter: float
    processing_capacity_per_min: float
    estimated_arrival_rate: float
    estimated_wait_minutes: float | None
    wait_display: str
    wait_type: str = "estimated_model"
    walk_time_mins: int
    congestion_level: str
    friendly_congestion_label: str
    is_accessible: bool
    accessibility_detail: str
    directions: str
    map_x: int
    map_y: int
    is_eligible: bool
    eligibility_reason: str
    telemetry_source: str
    last_telemetry_at: datetime
    telemetry_age_minutes: float
    is_stale: bool
    freshness_status: str
    forecasts: list[GateForecastHorizonSchema]
    forecast_confidence: str
    forecast_confidence_reason: str
    forecast_method: str = "deterministic_queue_balance"
    is_ml_model: bool = False
    is_demo: bool = True


class GateSnapshotPointSchema(BaseModel):
    gate_id: str
    gate_name: str
    queue_length: int
    estimated_wait_minutes: int
    processing_rate_per_min: int
    arrival_rate_per_min: float
    active_counters: int
    telemetry_source: str
    recorded_at: datetime


class AdminSuggestionSchema(BaseModel):
    id: str
    gate_id: str | None
    action_type: Literal[
        "open_counter",
        "redirect_visitors",
        "pause_recommendations",
        "request_staff",
    ]
    priority: Literal["High", "Medium", "Low"]
    title: str
    detail: str
    suggested_gate_id: str | None = None


class CongestionAlertDetailSchema(BaseModel):
    id: str
    venue_id: str
    gate_id: str | None
    alert_type: str
    title: str
    severity: str
    detail: str
    timestamp_label: str
    is_active: bool
    is_acknowledged: bool
    acknowledged_at: datetime | None
    acknowledged_by: str | None
    created_at: datetime
    is_demo: bool = True


class GateFlowSummarySchema(BaseModel):
    total_waiting: int
    average_wait_minutes: float | None
    open_gates_count: int
    closed_gates_count: int
    stale_gates_count: int
    active_alerts_count: int
    congestion_distribution: dict[str, int]


class VenueGateFlowResponse(BaseModel):
    venue_id: str
    venue_name: str
    evaluated_at: datetime
    stale_threshold_minutes: int
    allocation_ttl_minutes: int
    summary: GateFlowSummarySchema
    gates: list[GateFlowGateStatusSchema]
    alerts: list[CongestionAlertDetailSchema]
    suggestions: list[AdminSuggestionSchema]
    recent_snapshots: list[GateSnapshotPointSchema]
    telemetry_notice: str
    is_demo: bool = True


class GateForecastResponse(BaseModel):
    venue_id: str
    gate: GateFlowGateStatusSchema
    snapshots: list[GateSnapshotPointSchema]
    alerts: list[CongestionAlertDetailSchema]
    is_ml_model: bool = False
    telemetry_notice: str
    is_demo: bool = True


class GateRecommendationRequest(BaseModel):
    ticket_id: str | None = Field(default=None, max_length=64)
    user_id: str | None = Field(default=None, max_length=64)
    require_accessible: bool = False
    party_size: int = Field(default=1, ge=1, le=10)
    reserve_allocation: bool = True


class GateRecommendationCandidateSchema(BaseModel):
    gate: GateFlowGateStatusSchema
    estimated_total_entry_mins: float
    score: GateScoreBreakdownSchema


class GateExclusionReasonSchema(BaseModel):
    gate_id: str
    gate_name: str
    reason_code: str
    reason: str


class GateRecommendationResponse(BaseModel):
    venue_id: str
    ticket_id: str | None
    require_accessible: bool
    party_size: int
    has_recommendation: bool
    recommended_gate: GateRecommendationCandidateSchema | None
    alternative_gates: list[GateRecommendationCandidateSchema]
    excluded_gates: list[GateExclusionReasonSchema]
    estimated_total_entry_mins: float | None
    potential_time_savings_mins: int
    headline: str
    explanation: str
    staff_guidance: str | None = None
    data_freshness: str
    confidence: str
    allocation_expires_at: datetime | None = None
    weights_used: dict[str, float]
    is_demo: bool = True


class AdminGateUpdateRequest(BaseModel):
    operating_status: Literal[
        "Optimal", "Moderate", "Busy", "High Load", "Closed", "Restricted"
    ] | None = None
    queue_length: int | None = Field(default=None, ge=0, le=5000)
    open_counters: int | None = Field(default=None, ge=0, le=64)
    processing_rate_per_counter: float | None = Field(default=None, ge=0.0, le=60.0)
    estimated_arrival_rate: float | None = Field(default=None, ge=0.0, le=500.0)
    queue_capacity: int | None = Field(default=None, ge=10, le=5000)
    mark_telemetry_fresh: bool = True


class SimulateQueuesRequest(BaseModel):
    action: Literal[
        "adjust_gate",
        "crowd_surge",
        "redistribute",
        "stale_telemetry",
        "reset",
    ]
    gate_id: str | None = Field(default=None, max_length=64)
    target_gate_id: str | None = Field(default=None, max_length=64)
    queue_delta: int | None = Field(default=None, ge=-2000, le=2000)
    queue_length: int | None = Field(default=None, ge=0, le=5000)
    open_counters: int | None = Field(default=None, ge=0, le=64)
    arrival_rate_per_min: float | None = Field(default=None, ge=0.0, le=500.0)
    processing_rate_per_counter: float | None = Field(default=None, ge=0.0, le=60.0)
    operating_status: Literal[
        "Optimal", "Moderate", "Busy", "High Load", "Closed", "Restricted"
    ] | None = None
    surge_guests: int = Field(default=120, ge=10, le=1000)
    shift_guests: int = Field(default=40, ge=5, le=500)


class SimulateQueuesResponse(BaseModel):
    venue_id: str
    action: str
    message: str
    gateflow: VenueGateFlowResponse
    is_demo: bool = True
