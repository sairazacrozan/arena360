"""MongoDB Atlas conversation persistence with bounded session fallback for Arena Buddy."""
import asyncio
from datetime import datetime, timedelta, timezone
import logging
from typing import Any
import uuid
from fastapi import HTTPException, status

from app.config import get_settings
from app.services import mongo_service

logger = logging.getLogger("arena360.buddy_memory")

_MAX_STORED_MESSAGES_PER_CONVERSATION = 50
_session_fallback_store: dict[str, dict[str, Any]] = {}


def reset_buddy_memory_state() -> None:
    """Clear in-memory fallback conversations (used in test teardown)."""
    _session_fallback_store.clear()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return _utc_now()


def _normalize_doc_to_detail(doc: dict[str, Any], storage_mode: str) -> dict[str, Any]:
    return {
        "conversation_id": doc["conversation_id"],
        "venue_id": doc["venue_id"],
        "venue_name": doc.get("venue_name", doc["venue_id"]),
        "title": doc.get("title", "Venue chat"),
        "messages": doc.get("messages", []),
        "storage_mode": storage_mode,
        "updated_at": _as_utc(doc.get("updated_at")),
        "created_at": _as_utc(doc.get("created_at")),
    }


def _normalize_doc_to_summary(doc: dict[str, Any], storage_mode: str) -> dict[str, Any]:
    messages = doc.get("messages", [])
    last_preview = messages[-1]["text"][:110] if messages else "New conversation"
    return {
        "conversation_id": doc["conversation_id"],
        "venue_id": doc["venue_id"],
        "venue_name": doc.get("venue_name", doc["venue_id"]),
        "title": doc.get("title", "Venue chat"),
        "last_message_preview": last_preview,
        "message_count": len(messages),
        "storage_mode": storage_mode,
        "updated_at": _as_utc(doc.get("updated_at")),
        "created_at": _as_utc(doc.get("created_at")),
    }


async def _find_mongo_doc(conversation_id: str) -> dict[str, Any] | None:
    db = await mongo_service.get_active_database()
    if db is None:
        return None
    timeout_s = mongo_service.get_mongo_timeout_seconds()
    try:
        doc = await asyncio.wait_for(
            db[mongo_service.COLLECTION_AI_CONVERSATIONS].find_one(
                {"conversation_id": conversation_id},
                {"_id": 0},
            ),
            timeout=timeout_s,
        )
        mongo_service.mark_mongo_healthy()
        return doc
    except Exception as exc:
        mongo_service.mark_mongo_unavailable(exc)
        return None


async def create_or_load_conversation(
    *,
    user_id: str,
    venue_id: str,
    venue_name: str,
    conversation_id: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Load an existing user-owned conversation or create a new one."""
    now = _utc_now()
    if conversation_id:
        mongo_doc = await _find_mongo_doc(conversation_id)
        if mongo_doc is not None:
            if mongo_doc.get("user_id") != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this conversation.",
                )
            return _normalize_doc_to_detail(mongo_doc, "mongodb"), "mongodb"

        mem_doc = _session_fallback_store.get(conversation_id)
        if mem_doc is not None:
            if mem_doc.get("user_id") != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this conversation.",
                )
            return _normalize_doc_to_detail(mem_doc, "session_fallback"), "session_fallback"

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation was not found.",
        )

    new_id = f"conv-{uuid.uuid4().hex[:14]}"
    settings = get_settings()
    doc: dict[str, Any] = {
        "conversation_id": new_id,
        "user_id": user_id,
        "venue_id": venue_id,
        "venue_name": venue_name,
        "title": f"{venue_name} chat",
        "messages": [],
        "created_at": now,
        "updated_at": now,
        "expires_at": now + timedelta(seconds=max(3600, int(settings.mongo_conversations_retention_seconds))),
    }
    _session_fallback_store[new_id] = doc

    db = await mongo_service.get_active_database()
    if db is not None:
        timeout_s = mongo_service.get_mongo_timeout_seconds()
        try:
            await asyncio.wait_for(
                db[mongo_service.COLLECTION_AI_CONVERSATIONS].insert_one(dict(doc)),
                timeout=timeout_s,
            )
            mongo_service.mark_mongo_healthy()
            return _normalize_doc_to_detail(doc, "mongodb"), "mongodb"
        except Exception as exc:
            mongo_service.mark_mongo_unavailable(exc)

    return _normalize_doc_to_detail(doc, "session_fallback"), "session_fallback"


async def append_exchange(
    *,
    conversation_id: str,
    user_id: str,
    venue_id: str,
    venue_name: str,
    user_text: str,
    assistant_message: str,
    provider_mode: str,
    provider_notice: str | None,
    data_freshness: str,
    tool_executions: list[dict[str, Any]],
    cards: list[dict[str, Any]],
    pending_action: dict[str, Any] | None,
) -> str:
    """Append user + assistant messages to MongoDB (and session fallback) with sanitization."""
    now = _utc_now()
    user_msg = {
        "id": f"msg-{uuid.uuid4().hex[:10]}",
        "role": "user",
        "text": user_text,
        "created_at": now,
    }
    assistant_msg = {
        "id": f"msg-{uuid.uuid4().hex[:10]}",
        "role": "assistant",
        "text": assistant_message,
        "provider_mode": provider_mode,
        "provider_notice": provider_notice,
        "data_freshness": data_freshness,
        "tool_executions": mongo_service.sanitize_metadata(tool_executions),
        "cards": mongo_service.sanitize_metadata(cards),
        "pending_action": mongo_service.sanitize_metadata(pending_action) if pending_action else None,
        "created_at": _utc_now(),
    }

    settings = get_settings()
    expires_at = now + timedelta(seconds=max(3600, int(settings.mongo_conversations_retention_seconds)))

    mem_doc = _session_fallback_store.get(conversation_id)
    if mem_doc is None:
        mem_doc = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "venue_id": venue_id,
            "venue_name": venue_name,
            "title": user_text[:48] + ("..." if len(user_text) > 48 else ""),
            "messages": [],
            "created_at": now,
            "updated_at": now,
            "expires_at": expires_at,
        }
        _session_fallback_store[conversation_id] = mem_doc
    if mem_doc.get("title", "").endswith(" chat") and user_text:
        mem_doc["title"] = user_text[:48] + ("..." if len(user_text) > 48 else "")
    mem_doc["venue_id"] = venue_id
    mem_doc["venue_name"] = venue_name
    mem_doc["updated_at"] = now
    mem_doc["expires_at"] = expires_at
    mem_doc["messages"] = (mem_doc["messages"] + [user_msg, assistant_msg])[
        -_MAX_STORED_MESSAGES_PER_CONVERSATION:
    ]

    db = await mongo_service.get_active_database()
    if db is not None:
        timeout_s = mongo_service.get_mongo_timeout_seconds()
        try:
            await asyncio.wait_for(
                db[mongo_service.COLLECTION_AI_CONVERSATIONS].update_one(
                    {"conversation_id": conversation_id, "user_id": user_id},
                    {
                        "$set": {
                            "venue_id": venue_id,
                            "venue_name": venue_name,
                            "title": mem_doc["title"],
                            "updated_at": now,
                            "expires_at": expires_at,
                        },
                        "$setOnInsert": {
                            "created_at": now,
                        },
                        "$push": {
                            "messages": {
                                "$each": [user_msg, assistant_msg],
                                "$slice": -_MAX_STORED_MESSAGES_PER_CONVERSATION,
                            }
                        },
                    },
                    upsert=True,
                ),
                timeout=timeout_s,
            )
            mongo_service.mark_mongo_healthy()
            return "mongodb"
        except Exception as exc:
            mongo_service.mark_mongo_unavailable(exc)

    return "session_fallback"


async def update_action_status_in_history(
    *,
    user_id: str,
    action_id: str,
    new_status: str,
) -> None:
    """Keep stored preview cards in sync after an action is confirmed or cancelled."""
    for doc in _session_fallback_store.values():
        if doc.get("user_id") != user_id:
            continue
        for msg in doc.get("messages", []):
            pa = msg.get("pending_action")
            if isinstance(pa, dict) and pa.get("action_id") == action_id:
                pa["status"] = new_status

    db = await mongo_service.get_active_database()
    if db is not None:
        timeout_s = mongo_service.get_mongo_timeout_seconds()
        try:
            await asyncio.wait_for(
                db[mongo_service.COLLECTION_AI_CONVERSATIONS].update_many(
                    {
                        "user_id": user_id,
                        "messages.pending_action.action_id": action_id,
                    },
                    {
                        "$set": {
                            "messages.$[elem].pending_action.status": new_status,
                            "updated_at": _utc_now(),
                        }
                    },
                    array_filters=[{"elem.pending_action.action_id": action_id}],
                ),
                timeout=timeout_s,
            )
            mongo_service.mark_mongo_healthy()
        except Exception as exc:
            mongo_service.mark_mongo_unavailable(exc)


async def list_conversations(
    *,
    user_id: str,
    venue_id: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return user's recent conversations sorted by updated_at descending."""
    db = await mongo_service.get_active_database()
    if db is not None:
        timeout_s = mongo_service.get_mongo_timeout_seconds()
        query: dict[str, Any] = {"user_id": user_id}
        if venue_id:
            query["venue_id"] = venue_id
        try:
            cursor = (
                db[mongo_service.COLLECTION_AI_CONVERSATIONS]
                .find(query, {"_id": 0})
                .sort("updated_at", -1)
                .limit(limit)
            )
            docs = await asyncio.wait_for(cursor.to_list(length=limit), timeout=timeout_s)
            mongo_service.mark_mongo_healthy()
            return [_normalize_doc_to_summary(d, "mongodb") for d in docs]
        except Exception as exc:
            mongo_service.mark_mongo_unavailable(exc)

    mem_docs = [
        d
        for d in _session_fallback_store.values()
        if d.get("user_id") == user_id and (not venue_id or d.get("venue_id") == venue_id)
    ]
    mem_docs.sort(key=lambda d: _as_utc(d.get("updated_at")), reverse=True)
    return [_normalize_doc_to_summary(d, "session_fallback") for d in mem_docs[:limit]]


async def get_conversation(*, user_id: str, conversation_id: str) -> dict[str, Any]:
    doc = await _find_mongo_doc(conversation_id)
    storage_mode = "mongodb"
    if doc is None:
        doc = _session_fallback_store.get(conversation_id)
        storage_mode = "session_fallback"
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation was not found.",
        )
    if doc.get("user_id") != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this conversation.",
        )
    return _normalize_doc_to_detail(doc, storage_mode)


async def delete_conversation(*, user_id: str, conversation_id: str) -> None:
    doc = await _find_mongo_doc(conversation_id)
    mem_doc = _session_fallback_store.get(conversation_id)

    target = doc or mem_doc
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation was not found.",
        )
    if target.get("user_id") != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this conversation.",
        )

    _session_fallback_store.pop(conversation_id, None)
    db = await mongo_service.get_active_database()
    if db is not None:
        timeout_s = mongo_service.get_mongo_timeout_seconds()
        try:
            await asyncio.wait_for(
                db[mongo_service.COLLECTION_AI_CONVERSATIONS].delete_one(
                    {"conversation_id": conversation_id, "user_id": user_id}
                ),
                timeout=timeout_s,
            )
            mongo_service.mark_mongo_healthy()
        except Exception as exc:
            mongo_service.mark_mongo_unavailable(exc)
