"""Pydantic schemas for Milestone 8 Arena Buddy agentic AI API."""
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class BuddyChatRequest(BaseModel):
    venue_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    message: str = Field(..., min_length=1, max_length=1500)
    conversation_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    delivery_location_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    require_accessible: bool = False


class BuddyToolExecutionSummarySchema(BaseModel):
    tool_name: str
    label: str
    status: Literal["ok", "unavailable", "denied"] = "ok"


class BuddyRecommendationCardSchema(BaseModel):
    card_type: Literal[
        "menu_items",
        "entrance",
        "shuttles",
        "parking",
        "orders",
        "visit_plan",
        "passes",
        "fallback_checkout",
        "security_policy",
        "parking_pin",
        "concession_stock",
    ]
    title: str
    subtitle: str | None = None
    badge: str | None = None
    items: list[dict[str, Any]] = []
    cta_label: str | None = None
    cta_path: str | None = None
    is_simulated: bool = False


class BuddyPendingActionSchema(BaseModel):
    action_id: str
    action_type: Literal["food_order", "shuttle_reservation"]
    venue_id: str
    venue_name: str
    title: str
    summary: str
    details: dict[str, Any] = {}
    total_inr: float | None = None
    expires_at: datetime
    status: Literal["pending", "confirmed", "cancelled", "expired"] = "pending"
    fallback_url: str | None = None


class BuddyChatResponse(BaseModel):
    conversation_id: str
    venue_id: str
    venue_name: str
    assistant_message: str
    provider_mode: Literal["gemini", "fallback"]
    model_used: str | None = None
    provider_notice: str | None = None
    data_freshness: str
    tool_executions: list[BuddyToolExecutionSummarySchema] = []
    cards: list[BuddyRecommendationCardSchema] = []
    pending_action: BuddyPendingActionSchema | None = None
    suggested_followups: list[str] = []
    storage_mode: Literal["mongodb", "session_fallback"] = "mongodb"
    created_at: datetime


class BuddyMessageSchema(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    text: str
    provider_mode: Literal["gemini", "fallback"] | None = None
    provider_notice: str | None = None
    data_freshness: str | None = None
    tool_executions: list[BuddyToolExecutionSummarySchema] = []
    cards: list[BuddyRecommendationCardSchema] = []
    pending_action: BuddyPendingActionSchema | None = None
    created_at: datetime


class BuddyConversationSummarySchema(BaseModel):
    conversation_id: str
    venue_id: str
    venue_name: str
    title: str
    last_message_preview: str
    message_count: int
    storage_mode: Literal["mongodb", "session_fallback"] = "mongodb"
    updated_at: datetime
    created_at: datetime


class BuddyConversationDetailSchema(BaseModel):
    conversation_id: str
    venue_id: str
    venue_name: str
    title: str
    messages: list[BuddyMessageSchema] = []
    storage_mode: Literal["mongodb", "session_fallback"] = "mongodb"
    updated_at: datetime
    created_at: datetime


class BuddyActionConfirmResponse(BaseModel):
    action_id: str
    action_type: Literal["food_order", "shuttle_reservation"]
    status: Literal["confirmed"] = "confirmed"
    message: str
    transaction_reference: str
    secondary_references: list[str] = []
    venue_id: str
    total_inr: float | None = None
    destination_path: str
    destination_label: str


class BuddyActionCancelResponse(BaseModel):
    action_id: str
    status: Literal["cancelled"] = "cancelled"
    message: str
