"""Asynchronous MongoDB Atlas event store using PyMongo AsyncMongoClient."""
import asyncio
from datetime import datetime, timedelta, timezone
import logging
import time
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure, PyMongoError

from app.config import get_settings
from app.services.async_bridge import run_coro_sync

logger = logging.getLogger("arena360.mongo")

COLLECTION_OPERATIONAL_EVENTS = "operational_events"
COLLECTION_GATE_TELEMETRY = "gate_telemetry"
COLLECTION_ORDER_EVENTS = "order_events"
COLLECTION_TRANSPORT_EVENTS = "transport_events"
COLLECTION_AI_CONVERSATIONS = "ai_conversations"

ALL_COLLECTIONS = (
    COLLECTION_OPERATIONAL_EVENTS,
    COLLECTION_GATE_TELEMETRY,
    COLLECTION_ORDER_EVENTS,
    COLLECTION_TRANSPORT_EVENTS,
    COLLECTION_AI_CONVERSATIONS,
)

FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "qr_token",
        "raw_qr_token",
        "access_token",
        "refresh_token",
        "token",
        "jwt",
        "secret",
        "authorization",
        "cookie",
        "email",
        "phone",
    }
)

_CIRCUIT_BREAKER_SECONDS = 30.0

_override_db: Any = None
_loop_clients: dict[int, AsyncMongoClient[Any]] = {}
_indexes_ready_loops: set[int] = set()
_backoff_until: float = 0.0
_last_error: str | None = None
_last_error_code: str | None = None


def set_mongo_db_for_tests(db: Any | None) -> None:
    """Inject a mock or test database object cleanly."""
    global _override_db, _backoff_until, _last_error, _last_error_code
    _override_db = db
    _backoff_until = 0.0
    _last_error = None
    _last_error_code = None


def reset_mongo_state() -> None:
    global _override_db, _backoff_until, _last_error, _last_error_code
    _override_db = None
    _backoff_until = 0.0
    _last_error = None
    _last_error_code = None
    _indexes_ready_loops.clear()


def _is_configured() -> bool:
    if _override_db is not None:
        return True
    settings = get_settings()
    return bool(settings.mongodb_uri)


def _in_backoff() -> bool:
    return _backoff_until > time.monotonic()


def _mark_failure(exc: Exception) -> None:
    global _backoff_until, _last_error, _last_error_code
    _backoff_until = time.monotonic() + _CIRCUIT_BREAKER_SECONDS
    _last_error = type(exc).__name__
    if isinstance(exc, OperationFailure):
        _last_error_code = f"operation_failure_{exc.code}" if exc.code is not None else "operation_failure"
    else:
        _last_error_code = type(exc).__name__
    logger.warning(
        "MongoDB unavailable (%s); continuing with PostgreSQL as source of truth.",
        _last_error_code,
    )


def _mark_healthy() -> None:
    global _backoff_until, _last_error, _last_error_code
    _backoff_until = 0.0
    _last_error = None
    _last_error_code = None


def _get_timeout_seconds() -> float:
    settings = get_settings()
    return max(1.0, settings.mongo_timeout_ms / 1000.0)


async def _get_db() -> Any | None:
    if _override_db is not None:
        return _override_db
    settings = get_settings()
    if not settings.mongodb_uri:
        return None
    loop = asyncio.get_running_loop()
    loop_id = id(loop)
    client = _loop_clients.get(loop_id)
    if client is None:
        client = AsyncMongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=settings.mongo_timeout_ms,
            connectTimeoutMS=settings.mongo_timeout_ms,
            socketTimeoutMS=settings.mongo_timeout_ms,
        )
        _loop_clients[loop_id] = client
    return client[settings.mongodb_database]


async def close_mongo() -> None:
    """Close active PyMongo AsyncMongoClient connections cleanly."""
    for loop_id in list(_loop_clients.keys()):
        client = _loop_clients.pop(loop_id, None)
        _indexes_ready_loops.discard(loop_id)
        if client is not None:
            try:
                await client.close()
            except Exception:
                pass


def sanitize_metadata(data: Any) -> Any:
    """Strip secrets, raw tokens, and sensitive personal attributes before storing events."""
    if isinstance(data, dict):
        cleaned: dict[str, Any] = {}
        for key, value in data.items():
            lowered = str(key).strip().lower()
            if lowered in FORBIDDEN_METADATA_KEYS or any(
                bad in lowered for bad in ("password", "secret", "qr_token", "refresh_token", "access_token")
            ):
                continue
            cleaned[str(key)] = sanitize_metadata(value)
        return cleaned
    if isinstance(data, list):
        return [sanitize_metadata(item) for item in data]
    if isinstance(data, tuple):
        return [sanitize_metadata(item) for item in data]
    return data


async def ensure_indexes() -> bool:
    """Idempotently create required ARENA360 collections and indexes."""
    if not _is_configured():
        return False
    settings = get_settings()
    timeout_s = _get_timeout_seconds() + 1.0
    try:
        db = await _get_db()
        if db is None:
            return False

        existing = set(await asyncio.wait_for(db.list_collection_names(), timeout=timeout_s))
        for coll_name in ALL_COLLECTIONS:
            if coll_name not in existing:
                try:
                    await asyncio.wait_for(db.create_collection(coll_name), timeout=timeout_s)
                except Exception:
                    pass

        op_col = db[COLLECTION_OPERATIONAL_EVENTS]
        await asyncio.wait_for(
            op_col.create_index("event_id", unique=True, name="uq_event_id"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            op_col.create_index([("venue_id", 1), ("timestamp", -1)], name="ix_op_venue_ts"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            op_col.create_index("event_type", name="ix_op_type"),
            timeout=timeout_s,
        )

        gate_col = db[COLLECTION_GATE_TELEMETRY]
        await asyncio.wait_for(
            gate_col.create_index("event_id", unique=True, name="uq_event_id"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            gate_col.create_index([("venue_id", 1), ("timestamp", -1)], name="ix_gate_venue_ts"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            gate_col.create_index("expires_at", expireAfterSeconds=0, name="ttl_gate_telemetry"),
            timeout=timeout_s,
        )

        order_col = db[COLLECTION_ORDER_EVENTS]
        await asyncio.wait_for(
            order_col.create_index("event_id", unique=True, name="uq_event_id"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            order_col.create_index([("venue_id", 1), ("timestamp", -1)], name="ix_order_venue_ts"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            order_col.create_index("entity_id", name="ix_order_entity"),
            timeout=timeout_s,
        )

        transport_col = db[COLLECTION_TRANSPORT_EVENTS]
        await asyncio.wait_for(
            transport_col.create_index("event_id", unique=True, name="uq_event_id"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            transport_col.create_index([("venue_id", 1), ("timestamp", -1)], name="ix_transport_venue_ts"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            transport_col.create_index("entity_id", name="ix_transport_entity"),
            timeout=timeout_s,
        )

        conv_col = db[COLLECTION_AI_CONVERSATIONS]
        await asyncio.wait_for(
            conv_col.create_index("conversation_id", unique=True, name="uq_conversation_id"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            conv_col.create_index([("user_id", 1), ("updated_at", -1)], name="ix_ai_conv_user_updated"),
            timeout=timeout_s,
        )
        await asyncio.wait_for(
            conv_col.create_index("expires_at", expireAfterSeconds=0, name="ttl_ai_conversations"),
            timeout=timeout_s,
        )

        if _override_db is None:
            _indexes_ready_loops.add(id(asyncio.get_running_loop()))
        _mark_healthy()
        logger.info("MongoDB Atlas collections and indexes ensured on %s.", settings.mongodb_database)
        return True
    except Exception as exc:
        _mark_failure(exc)
        return False


async def init_mongo() -> dict[str, Any]:
    """Initialize MongoDB collections/indexes during FastAPI lifespan startup."""
    if not _is_configured():
        return {"status": "disabled", "database": get_settings().mongodb_database, "collections": []}
    await ensure_indexes()
    return await ping_health()


async def ping_health() -> dict[str, Any]:
    """Return sanitized MongoDB Atlas connectivity and collection status."""
    settings = get_settings()
    if not _is_configured():
        return {
            "status": "disabled",
            "database": settings.mongodb_database,
            "collections": [],
            "latency_ms": None,
        }

    t0 = time.perf_counter()
    try:
        db = await _get_db()
        if db is None:
            return {
                "status": "disabled",
                "database": settings.mongodb_database,
                "collections": [],
                "latency_ms": None,
            }
        timeout_s = _get_timeout_seconds()
        res = await asyncio.wait_for(db.command("ping"), timeout=timeout_s)
        cols = await asyncio.wait_for(db.list_collection_names(), timeout=timeout_s)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if res.get("ok"):
            _mark_healthy()
            return {
                "status": "connected",
                "database": settings.mongodb_database,
                "collections": sorted(cols),
                "latency_ms": latency_ms,
            }
        return {
            "status": "unavailable",
            "database": settings.mongodb_database,
            "collections": [],
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        _mark_failure(exc)
        return {
            "status": "unavailable",
            "database": settings.mongodb_database,
            "collections": [],
            "latency_ms": None,
            "error": _last_error_code or type(exc).__name__,
        }


def _target_domain_collection(event_type: str) -> str | None:
    if event_type.startswith("order."):
        return COLLECTION_ORDER_EVENTS
    if event_type.startswith("gate."):
        return COLLECTION_GATE_TELEMETRY
    if event_type.startswith("shuttle.") or event_type.startswith("parking."):
        return COLLECTION_TRANSPORT_EVENTS
    return None


async def _insert_deduplicated(collection: Any, doc: dict[str, Any], timeout_s: float) -> bool:
    try:
        await asyncio.wait_for(collection.insert_one(doc), timeout=timeout_s)
        return True
    except DuplicateKeyError:
        return False


async def record_event(
    *,
    event_id: str,
    event_type: str,
    venue_id: str,
    entity_id: str,
    entity_type: str,
    source: str,
    metadata: dict[str, Any] | None = None,
    timestamp: datetime | None = None,
) -> bool:
    """Persist a sanitized operational event to MongoDB without failing callers."""
    if not _is_configured() or _in_backoff():
        return False

    settings = get_settings()
    timeout_s = _get_timeout_seconds()
    ts = timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    else:
        ts = ts.astimezone(timezone.utc)

    sanitized_meta = sanitize_metadata(metadata or {})
    base_doc: dict[str, Any] = {
        "event_id": event_id,
        "event_type": event_type,
        "venue_id": venue_id,
        "entity_id": entity_id,
        "entity_type": entity_type,
        "timestamp": ts,
        "source": source,
        "metadata": sanitized_meta,
    }

    try:
        db = await _get_db()
        if db is None:
            return False

        if _override_db is None:
            loop_id = id(asyncio.get_running_loop())
            if loop_id not in _indexes_ready_loops:
                await ensure_indexes()

        inserted_op = await _insert_deduplicated(
            db[COLLECTION_OPERATIONAL_EVENTS],
            dict(base_doc),
            timeout_s,
        )

        domain_coll_name = _target_domain_collection(event_type)
        inserted_domain = False
        if domain_coll_name is not None:
            domain_doc = dict(base_doc)
            if domain_coll_name == COLLECTION_GATE_TELEMETRY:
                domain_doc["expires_at"] = ts + timedelta(
                    seconds=max(60, int(settings.mongo_telemetry_retention_seconds))
                )
            inserted_domain = await _insert_deduplicated(
                db[domain_coll_name],
                domain_doc,
                timeout_s,
            )

        _mark_healthy()
        return inserted_op or inserted_domain
    except (PyMongoError, TimeoutError, asyncio.TimeoutError, Exception) as exc:
        _mark_failure(exc)
        return False


def sync_record_event(**kwargs: Any) -> bool:
    """Thread-safe wrapper to record an event from synchronous PostgreSQL routes/services."""
    if not _is_configured() or _in_backoff():
        return False
    ok, result = run_coro_sync(record_event(**kwargs), timeout=_get_timeout_seconds() + 0.5)
    return bool(ok and result)


def is_mongo_ready() -> bool:
    return _is_configured() and not _in_backoff()


def mark_mongo_unavailable(exc: Exception) -> None:
    _mark_failure(exc)


def mark_mongo_healthy() -> None:
    _mark_healthy()


def get_mongo_timeout_seconds() -> float:
    return _get_timeout_seconds()


async def get_active_database() -> Any | None:
    """Return active MongoDB database if configured and not in failure backoff."""
    if not _is_configured() or _in_backoff():
        return None
    db = await _get_db()
    if db is not None and _override_db is None:
        loop_id = id(asyncio.get_running_loop())
        if loop_id not in _indexes_ready_loops:
            await ensure_indexes()
            if _in_backoff():
                return None
    return db
