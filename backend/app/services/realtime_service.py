"""Post-commit real-time & transactional outbox orchestrator for Redis, MongoDB, and WebSockets."""
from datetime import datetime, timezone
import json
import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OutboxEvent
from app.services import mongo_service, redis_service
from app.services.async_bridge import run_coro_sync
from app.services.ws_manager import ws_manager

logger = logging.getLogger("arena360.realtime")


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


def enqueue_outbox_event(
    db: Session,
    *,
    event_type: str,
    venue_id: str,
    entity_id: str,
    entity_type: str,
    source: str,
    payload: dict[str, Any],
    target_user_id: str | None = None,
    target_vendor_id: str | None = None,
    target_runner_id: str | None = None,
    broadcast_ws: bool = True,
    invalidate_caches: bool = False,
) -> OutboxEvent:
    """Stage an outbox row inside the caller's PostgreSQL transaction before commit."""
    row = OutboxEvent(
        event_id=f"evt-{uuid.uuid4().hex}",
        event_type=event_type,
        venue_id=venue_id,
        entity_id=str(entity_id),
        entity_type=entity_type,
        source=source,
        payload_json=json.dumps(payload, default=str),
        target_user_id=target_user_id,
        target_vendor_id=target_vendor_id,
        target_runner_id=target_runner_id,
        broadcast_ws=broadcast_ws,
        invalidate_caches=invalidate_caches,
        status="pending",
        attempts=0,
    )
    db.add(row)
    return row


def flush_outbox_events(
    db: Session,
    event_ids: list[str] | None = None,
    limit: int = 20,
) -> int:
    """Publish pending transactional outbox rows post-commit with bounded retries."""
    max_attempts = max(1, int(get_settings().outbox_max_attempts))
    stmt = select(OutboxEvent).where(OutboxEvent.status == "pending")
    if event_ids:
        stmt = stmt.where(OutboxEvent.event_id.in_(event_ids))
    rows = list(db.scalars(stmt.order_by(OutboxEvent.id.asc()).limit(limit)))
    if not rows:
        return 0

    published = 0
    for row in rows:
        row.attempts += 1
        try:
            payload = json.loads(row.payload_json) if row.payload_json else {}
            ok, _ = run_coro_sync(
                emit_event(
                    event_id=row.event_id,
                    event_type=row.event_type,
                    venue_id=row.venue_id,
                    entity_id=row.entity_id,
                    entity_type=row.entity_type,
                    source=row.source,
                    ws_payload=payload,
                    mongo_metadata=payload,
                    target_user_id=row.target_user_id,
                    target_vendor_id=row.target_vendor_id,
                    target_runner_id=row.target_runner_id,
                    invalidate_caches=row.invalidate_caches,
                    broadcast_ws=row.broadcast_ws,
                    timestamp=row.created_at,
                ),
                timeout=3.5,
            )
            if ok:
                row.status = "published"
                row.published_at = datetime.now(timezone.utc)
                row.last_error = None
                published += 1
            else:
                row.last_error = "Realtime bridge unavailable"
                if row.attempts >= max_attempts:
                    row.status = "failed"
        except Exception as exc:
            logger.warning("Outbox publish error for %s: %s", row.event_id, type(exc).__name__)
            row.last_error = type(exc).__name__[:240]
            if row.attempts >= max_attempts:
                row.status = "failed"

    try:
        db.commit()
    except Exception:
        db.rollback()
    return published
