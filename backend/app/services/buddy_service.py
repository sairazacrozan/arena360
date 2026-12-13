"""Arena Buddy agentic orchestration coordinating Gemini, tools, memory, and fallbacks."""
import asyncio
from datetime import datetime, timezone
from typing import Any
from fastapi import HTTPException, status
from google.genai import types
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DeliveryLocation, Venue
from app.schemas.buddy import (
    BuddyChatRequest,
    BuddyChatResponse,
)
from app.security import AuthenticatedUser
from app.services import buddy_memory_service, redis_service
from app.services.buddy_fallback_service import generate_fallback_reply
from app.services.buddy_prompts import build_system_instruction
from app.services.buddy_tools import (
    BuddyToolContext,
    execute_tool,
    get_gemini_tool_declarations,
)
from app.services.gemini_provider import gemini_provider


def _venue_starter_followups(venue_type: str) -> list[str]:
    spot_word = (
        "cabana or lounger"
        if venue_type in ("waterpark", "resort")
        else "table or zone"
        if venue_type == "amusement_park"
        else "seat or lounge"
    )
    return [
        "Which entrance has the shortest waiting time?",
        "Find me vegetarian food under ₹300.",
        "Find a shuttle with two available seats.",
        f"Can I get food delivered to my {spot_word}?",
        "Plan my visit with minimum waiting time.",
    ]


def _build_gemini_history(messages: list[dict[str, Any]], max_messages: int) -> list[types.Content]:
    trimmed = messages[-max(2, max_messages):] if messages else []
    contents: list[types.Content] = []
    for msg in trimmed:
        role = "model" if msg.get("role") == "assistant" else "user"
        text = str(msg.get("text", "")).strip()
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    return contents


async def handle_chat(
    *,
    db: Session,
    actor: AuthenticatedUser,
    payload: BuddyChatRequest,
) -> BuddyChatResponse:
    settings = get_settings()
    allowed, _remaining = await redis_service.check_and_increment_buddy_rate_limit(actor.user_id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You have sent many Arena Buddy messages in a short time. Please wait a moment and try again.",
        )

    def _load_venue_and_loc() -> tuple[Venue, str | None]:
        v = db.scalar(select(Venue).where(Venue.id == payload.venue_id))
        if v is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Venue '{payload.venue_id}' was not found.",
            )
        loc_label = None
        if payload.delivery_location_id:
            loc = db.scalar(
                select(DeliveryLocation).where(
                    DeliveryLocation.id == payload.delivery_location_id,
                    DeliveryLocation.venue_id == v.id,
                    DeliveryLocation.is_active.is_(True),
                )
            )
            if loc is not None:
                loc_label = f"{loc.short_label} ({loc.type_label})"
        return v, loc_label

    venue, selected_loc_label = await asyncio.to_thread(_load_venue_and_loc)

    conv_detail, initial_storage = await buddy_memory_service.create_or_load_conversation(
        user_id=actor.user_id,
        venue_id=venue.id,
        venue_name=venue.name,
        conversation_id=payload.conversation_id,
    )
    conversation_id = conv_detail["conversation_id"]

    actions_enabled = redis_service.can_persist_secure_actions()
    system_instruction = build_system_instruction(
        venue=venue,
        actor=actor,
        selected_delivery_label=selected_loc_label,
        actions_enabled=actions_enabled,
    )

    tool_ctx = BuddyToolContext(
        db=db,
        actor=actor,
        venue=venue,
        default_delivery_location_id=payload.delivery_location_id,
        default_require_accessible=payload.require_accessible,
    )

    contents = _build_gemini_history(
        conv_detail.get("messages", []),
        settings.buddy_max_history_messages,
    )
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=payload.message.strip())]))

    declarations = get_gemini_tool_declarations()
    max_rounds = max(1, min(8, int(settings.buddy_max_tool_rounds)))

    provider_mode = "gemini"
    model_used: str | None = None
    provider_notice: str | None = None
    assistant_text = ""

    for _round in range(max_rounds):
        turn = await gemini_provider.generate_turn(
            contents=contents,
            system_instruction=system_instruction,
            tool_declarations=declarations,
        )
        if not turn.ok:
            provider_mode = "fallback"
            model_used = turn.model_used
            assistant_text, provider_notice = await generate_fallback_reply(
                message=payload.message,
                ctx=tool_ctx,
                error_reason=turn.error_code,
            )
            break

        model_used = turn.model_used
        if not turn.function_calls:
            assistant_text = turn.text or "Here is what I found for your visit."
            break

        if turn.model_content is not None:
            contents.append(turn.model_content)

        response_parts: list[types.Part] = []
        for fc in turn.function_calls[:6]:
            tool_result = await execute_tool(fc.name, fc.args, tool_ctx)
            response_parts.append(
                types.Part.from_function_response(
                    name=fc.name,
                    response={"result": tool_result},
                )
            )
        contents.append(types.Content(role="user", parts=response_parts))
    else:
        # Exhausted max_rounds cleanly
        provider_mode = "fallback"
        assistant_text, provider_notice = await generate_fallback_reply(
            message=payload.message,
            ctx=tool_ctx,
            error_reason="max_tool_rounds",
        )

    if not assistant_text:
        provider_mode = "fallback"
        assistant_text, provider_notice = await generate_fallback_reply(
            message=payload.message,
            ctx=tool_ctx,
            error_reason="empty_output",
        )

    data_freshness = (
        f"Verified against ARENA360 services at {datetime.now(timezone.utc).strftime('%H:%M UTC')} (simulated queue/parking telemetry)"
    )

    storage_mode = await buddy_memory_service.append_exchange(
        conversation_id=conversation_id,
        user_id=actor.user_id,
        venue_id=venue.id,
        venue_name=venue.name,
        user_text=payload.message.strip(),
        assistant_message=assistant_text,
        provider_mode=provider_mode,
        provider_notice=provider_notice,
        data_freshness=data_freshness,
        tool_executions=[t.model_dump() for t in tool_ctx.tool_executions],
        cards=[c.model_dump() for c in tool_ctx.cards],
        pending_action=tool_ctx.pending_action.model_dump(mode="json") if tool_ctx.pending_action else None,
    )

    return BuddyChatResponse(
        conversation_id=conversation_id,
        venue_id=venue.id,
        venue_name=venue.name,
        assistant_message=assistant_text,
        provider_mode=provider_mode,
        model_used=model_used if provider_mode == "gemini" else None,
        provider_notice=provider_notice,
        data_freshness=data_freshness,
        tool_executions=tool_ctx.tool_executions,
        cards=tool_ctx.cards,
        pending_action=tool_ctx.pending_action,
        suggested_followups=_venue_starter_followups(venue.venue_type),
        storage_mode=storage_mode or initial_storage,
        created_at=datetime.now(timezone.utc),
    )
