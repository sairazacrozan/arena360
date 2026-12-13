"""Post-commit real-time orchestrator for Redis cache invalidation, MongoDB event logs, and WebSockets."""
from datetime import datetime, timezone
import uuid
from typing import Any

from app.services import mongo_service, redis_service
from app.services.async_bridge import run_coro_sync
from app.services.ws_manager import ws_manager


async def emit_event(
    *,
    event_type: str,
    venue_id: str,
    entity_id: str,
    entity_type: str,
    source: str,
    ws_payload: dict[str, Any],
    mongo_metadata: dict[str, Any] | None = None,
    target_user_id: str | None = None,
    target_vendor_id: str | None = None,
    target_runner_id: str | None = None,
    invalidate_caches: bool = False,
    broadcast_ws: bool = True,
    event_id: str | None = None,
    timestamp: datetime | None = None,
) -> str:
    """Dispatch cache invalidation, MongoDB event recording, and WS delivery safely."""
    resolved_event_id = event_id or f"evt-{uuid.uuid4().hex}"
    ts = timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    else:
        ts = ts.astimezone(timezone.utc)

    if invalidate_caches:
        await redis_service.invalidate_venue_caches(venue_id)

    await mongo_service.record_event(
        event_id=resolved_event_id,
        event_type=event_type,
        venue_id=venue_id,
        entity_id=entity_id,
        entity_type=entity_type,
        source=source,
        metadata=mongo_metadata if mongo_metadata is not None else ws_payload,
        timestamp=ts,
    )

    if broadcast_ws:
        await ws_manager.broadcast_event(
            event_id=resolved_event_id,
            event_type=event_type,
            venue_id=venue_id,
            payload=ws_payload,
            target_user_id=target_user_id,
            target_vendor_id=target_vendor_id,
            target_runner_id=target_runner_id,
            timestamp=ts.isoformat(),
        )

    return resolved_event_id


def sync_emit_event(**kwargs: Any) -> str | None:
    """Invoke emit_event safely from synchronous post-commit service code."""
    ok, event_id = run_coro_sync(emit_event(**kwargs), timeout=3.5)
    return event_id if ok else None
