from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DemoPassRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    requires_accessible: bool = False


class TicketDetailSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    venue_id: str
    venue_name: str
    user_id: str
    pass_code: str
    qr_token: str | None = None
    title: str
    subtitle: str
    tier: str
    holder_name: str
    valid_zone: str
    date_display: str
    location_meta: str
    status: str
    requires_accessible: bool
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    entry_status: str
    is_currently_valid: bool = True
    validity_status: str = "valid"
    eligibility_reason: str | None = None
    validated_at: datetime | None = None
    validated_gate_id: str | None = None
    permitted_gate_ids: list[str]
    permitted_gate_names: list[str]
    is_demo: bool = True


class TicketQrResponse(BaseModel):
    ticket_id: str
    pass_code: str
    qr_token: str
    svg_markup: str
    note: str


class TicketValidateRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    gate_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    ticket_ref_or_token: str = Field(..., min_length=4, max_length=128)


class TicketValidateResponse(BaseModel):
    valid: bool
    outcome: str
    message: str
    ticket_id: str | None = None
    pass_code: str | None = None
    gate_id: str
    gate_name: str | None = None
    entry_status: str | None = None
    validated_at: datetime | None = None
    holder_label: str | None = None


class TicketValidationLogSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    venue_id: str
    ticket_id: str | None
    submitted_reference: str
    gate_id: str
    staff_user_id: str | None
    outcome: str
    message: str
    validated_at: datetime


class GateThroughputGateSchema(BaseModel):
    gate_id: str
    gate_name: str
    total_attempts: int
    successful_admissions: int
    rejected_scans: int
    duplicate_attempts: int
    expired_rejections: int
    wrong_gate_rejections: int


class GateThroughputBucketSchema(BaseModel):
    minute_label: str
    admissions: int
    rejections: int
    total: int


class GateThroughputResponse(BaseModel):
    venue_id: str
    venue_name: str
    total_attempts: int
    successful_admissions: int
    rejected_scans: int
    duplicate_attempts: int
    expired_rejections: int
    wrong_gate_rejections: int
    admissions_per_minute: float
    peak_admissions_per_minute: int
    per_gate_breakdown: list[GateThroughputGateSchema]
    minute_buckets: list[GateThroughputBucketSchema]
    recent_validations: list[TicketValidationLogSchema]
    is_simulated_telemetry: bool = False
    metrics_source_label: str = "Application-recorded gate scan logs (PostgreSQL)"
    generated_at: datetime
