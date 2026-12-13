"""Authenticated REST endpoints for Arena Buddy AI chat, history, and safe action confirmation."""
from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.buddy import (
    BuddyActionCancelResponse,
    BuddyActionConfirmResponse,
    BuddyChatRequest,
    BuddyChatResponse,
    BuddyConversationDetailSchema,
    BuddyConversationSummarySchema,
)
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import buddy_action_service, buddy_memory_service, buddy_service

router = APIRouter(prefix="/api/buddy", tags=["buddy"])


@router.post("/chat", response_model=BuddyChatResponse)
async def chat_with_arena_buddy(
    payload: BuddyChatRequest,
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> BuddyChatResponse:
    return await buddy_service.handle_chat(db=db, actor=actor, payload=payload)


@router.get("/conversations", response_model=list[BuddyConversationSummarySchema])
async def list_buddy_conversations(
    venue_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    limit: int = Query(default=20, ge=1, le=50),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> list[BuddyConversationSummarySchema]:
    rows = await buddy_memory_service.list_conversations(
        user_id=actor.user_id,
        venue_id=venue_id,
        limit=limit,
    )
    return [BuddyConversationSummarySchema.model_validate(r) for r in rows]


@router.get("/conversations/{conversation_id}", response_model=BuddyConversationDetailSchema)
async def get_buddy_conversation(
    conversation_id: str = Path(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> BuddyConversationDetailSchema:
    detail = await buddy_memory_service.get_conversation(
        user_id=actor.user_id,
        conversation_id=conversation_id,
    )
    return BuddyConversationDetailSchema.model_validate(detail)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_buddy_conversation(
    conversation_id: str = Path(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> Response:
    await buddy_memory_service.delete_conversation(
        user_id=actor.user_id,
        conversation_id=conversation_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/actions/{action_id}/confirm", response_model=BuddyActionConfirmResponse)
async def confirm_buddy_action(
    action_id: str = Path(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> BuddyActionConfirmResponse:
    return await buddy_action_service.confirm_pending_action(
        db=db,
        action_id=action_id,
        actor=actor,
    )


@router.post("/actions/{action_id}/cancel", response_model=BuddyActionCancelResponse)
async def cancel_buddy_action(
    action_id: str = Path(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> BuddyActionCancelResponse:
    return await buddy_action_service.cancel_pending_action(
        action_id=action_id,
        actor=actor,
    )
