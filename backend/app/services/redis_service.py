"""Asynchronous Upstash Redis service with bounded timeouts, env namespacing, and local fallback."""
import asyncio
import hashlib
import json
import logging
import time
from typing import Any

from upstash_redis.asyncio import Redis

from app.config import get_settings
from app.services.async_bridge import run_coro_sync

logger = logging.getLogger("arena360.redis")

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300

_CIRCUIT_BREAKER_SECONDS = 15.0

_override_client: Any = None
_loop_clients: dict[int, Redis] = {}
_backoff_until: float = 0.0
_last_error: str | None = None
_in_memory_ws_tickets: dict[str, tuple[float, dict[str, Any]]] = {}
_buddy_rate_fallback: dict[str, list[float]] = {}
_ticket_issue_rate_fallback: dict[str, list[float]] = {}


def set_redis_client_for_tests(client: Any | None) -> None:
    """Override the Redis client in unit tests cleanly."""
    global _override_client, _backoff_until, _last_error
    _override_client = client
    _backoff_until = 0.0
    _last_error = None


def reset_redis_state() -> None:
    """Clear cached state and in-memory WS tickets (used in test teardown)."""
    global _override_client, _backoff_until, _last_error
    _override_client = None
    _backoff_until = 0.0
    _last_error = None
    _in_memory_ws_tickets.clear()
    _buddy_rate_fallback.clear()
    _ticket_issue_rate_fallback.clear()


def reset_ticket_issuance_rate_limiter() -> None:
    """Clear local fallback ticket issuance rate-limit buckets."""
    _ticket_issue_rate_fallback.clear()


def namespaced_key(key: str) -> str:
    """Prefix every key with environment namespace to isolate development from production."""
    settings = get_settings()
    env = (settings.environment or "development").strip().lower()
    cleaned = key.lstrip(":")
    return f"arena360:{env}:{cleaned}"


def _hash_identifier(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def _is_configured() -> bool:
    if _override_client is not None:
        return True
    settings = get_settings()
    return bool(settings.upstash_redis_rest_url and settings.upstash_redis_rest_token)


def _in_backoff() -> bool:
    return _backoff_until > time.monotonic()


def _mark_failure(exc: Exception) -> None:
    global _backoff_until, _last_error
    _backoff_until = time.monotonic() + _CIRCUIT_BREAKER_SECONDS
    _last_error = type(exc).__name__
    logger.warning("Upstash Redis unavailable (%s); using local fallback.", _last_error)


def _mark_healthy() -> None:
    global _backoff_until, _last_error
    _backoff_until = 0.0
    _last_error = None


async def _get_client() -> Any | None:
    if _override_client is not None:
        return _override_client
    settings = get_settings()
    if not settings.upstash_redis_rest_url or not settings.upstash_redis_rest_token:
        return None
    loop = asyncio.get_running_loop()
    loop_id = id(loop)
    client = _loop_clients.get(loop_id)
    if client is None:
        client = Redis(
            url=settings.upstash_redis_rest_url,
            token=settings.upstash_redis_rest_token,
            rest_retries=1,
            rest_retry_interval=0.25,
        )
        _loop_clients[loop_id] = client
    return client


async def close_redis() -> None:
    """Close Redis REST clients bound to active loops."""
    for loop_id in list(_loop_clients.keys()):
        client = _loop_clients.pop(loop_id, None)
        if client is not None:
            try:
                await client.close()
            except Exception:
                pass


async def init_redis() -> dict[str, Any]:
    """Initialize and verify Redis connectivity during FastAPI startup."""
    return await ping_health()


async def ping_health() -> dict[str, Any]:
    """Return sanitized Redis health status without exposing URLs or tokens."""
    settings = get_settings()
    if not _is_configured():
        return {
            "status": "disabled",
            "mode": "memory_fallback",
            "namespace": f"arena360:{settings.environment}",
            "latency_ms": None,
        }

    t0 = time.perf_counter()
    try:
        client = await _get_client()
        if client is None:
            return {
                "status": "disabled",
                "mode": "memory_fallback",
                "namespace": f"arena360:{settings.environment}",
                "latency_ms": None,
            }
        pong = await asyncio.wait_for(client.ping(), timeout=settings.redis_timeout_seconds)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if str(pong).upper() == "PONG" or pong is True:
            _mark_healthy()
            return {
                "status": "connected",
                "mode": "upstash",
                "namespace": f"arena360:{settings.environment}",
                "latency_ms": latency_ms,
            }
        return {
            "status": "unavailable",
            "mode": "memory_fallback",
            "namespace": f"arena360:{settings.environment}",
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        _mark_failure(exc)
        return {
            "status": "unavailable",
            "mode": "memory_fallback",
            "namespace": f"arena360:{settings.environment}",
            "latency_ms": None,
            "error": type(exc).__name__,
        }


async def get_json(key: str) -> Any | None:
    """Read and deserialize a JSON cache entry from Redis."""
    if not _is_configured() or _in_backoff():
        return None
    settings = get_settings()
    try:
        client = await _get_client()
        if client is None:
            return None
        raw = await asyncio.wait_for(
            client.get(namespaced_key(key)),
            timeout=settings.redis_timeout_seconds,
        )
        _mark_healthy()
        if raw is None:
            return None
        if isinstance(raw, (dict, list)):
            return raw
        return json.loads(raw)
    except Exception as exc:
        _mark_failure(exc)
        return None


async def set_json(key: str, value: Any, ttl_seconds: int) -> bool:
    """Serialize and cache a JSON value in Redis with explicit TTL."""
    if not _is_configured() or _in_backoff():
        return False
    settings = get_settings()
    try:
        client = await _get_client()
        if client is None:
            return False
        payload = json.dumps(value, default=str)
        await asyncio.wait_for(
            client.set(namespaced_key(key), payload, ex=max(1, int(ttl_seconds))),
            timeout=settings.redis_timeout_seconds,
        )
        _mark_healthy()
        return True
    except Exception as exc:
        _mark_failure(exc)
        return False


async def delete_keys(*keys: str) -> int:
    """Delete one or more cache keys by un-prefixed logical key name."""
    if not keys or not _is_configured() or _in_backoff():
        return 0
    settings = get_settings()
    try:
        client = await _get_client()
        if client is None:
            return 0
        prefixed = [namespaced_key(k) for k in keys]
        deleted = await asyncio.wait_for(
            client.delete(*prefixed),
            timeout=settings.redis_timeout_seconds,
        )
        _mark_healthy()
        return int(deleted or 0)
    except Exception as exc:
        _mark_failure(exc)
        return 0


def concession_menu_cache_key(venue_id: str, vendor_id: str) -> str:
    return f"concessions:{venue_id}:vendor:{vendor_id}:menu"


async def invalidate_venue_caches(venue_id: str, vendor_ids: list[str] | None = None) -> None:
    """Invalidate public venue, GateFlow, and optional concession cache keys for a venue."""
    keys = [
        "venues:list",
        f"venues:{venue_id}:detail",
        f"venues:{venue_id}:gates",
        f"venues:{venue_id}:vendors",
        f"venues:{venue_id}:delivery_locations",
        f"gateflow:{venue_id}:public",
        f"gateflow:{venue_id}:alerts:active",
        f"gateflow:{venue_id}:alerts:all",
    ]
    for vid in vendor_ids or []:
        keys.append(f"vendors:{vid}:menu")
        keys.append(concession_menu_cache_key(venue_id, vid))
    await delete_keys(*keys)


async def invalidate_concession_caches(venue_id: str, vendor_ids: list[str]) -> None:
    """Invalidate venue-scoped and vendor-scoped concession availability cache entries."""
    keys = [f"venues:{venue_id}:vendors"]
    for vid in vendor_ids:
        keys.append(f"vendors:{vid}:menu")
        keys.append(concession_menu_cache_key(venue_id, vid))
    await delete_keys(*keys)


async def check_login_rate_limit(rate_key: str) -> bool | None:
    """Check whether login rate_key is blocked in Redis. Returns None when Redis is unavailable."""
    if not _is_configured() or _in_backoff():
        return None
    settings = get_settings()
    redis_key = namespaced_key(f"ratelimit:login:{_hash_identifier(rate_key)}")
    try:
        client = await _get_client()
        if client is None:
            return None
        count = await asyncio.wait_for(client.get(redis_key), timeout=settings.redis_timeout_seconds)
        _mark_healthy()
        return int(count or 0) >= MAX_LOGIN_ATTEMPTS
    except Exception as exc:
        _mark_failure(exc)
        return None


async def record_login_failure(rate_key: str) -> int | None:
    """Increment failed login counter in Redis and set expiry window on first failure."""
    if not _is_configured() or _in_backoff():
        return None
    settings = get_settings()
    redis_key = namespaced_key(f"ratelimit:login:{_hash_identifier(rate_key)}")
    try:
        client = await _get_client()
        if client is None:
            return None
        count = await asyncio.wait_for(client.incr(redis_key), timeout=settings.redis_timeout_seconds)
        if int(count) == 1:
            await asyncio.wait_for(
                client.expire(redis_key, LOGIN_WINDOW_SECONDS),
                timeout=settings.redis_timeout_seconds,
            )
        _mark_healthy()
        return int(count)
    except Exception as exc:
        _mark_failure(exc)
        return None


async def reset_login_rate_limit(rate_key: str) -> bool:
    """Clear distributed failed login counter on successful authentication."""
    if not _is_configured() or _in_backoff():
        return False
    deleted = await delete_keys(f"ratelimit:login:{_hash_identifier(rate_key)}")
    return deleted >= 0


async def store_ws_ticket(ticket: str, claims: dict[str, Any], ttl_seconds: int | None = None) -> None:
    """Store short-lived single-use WebSocket auth ticket in Redis with in-memory fallback."""
    settings = get_settings()
    ttl = max(5, int(ttl_seconds or settings.ws_ticket_ttl_seconds))
    now = time.monotonic()
    # Always prune expired fallback tickets
    expired = [k for k, (exp, _) in _in_memory_ws_tickets.items() if exp <= now]
    for k in expired:
        _in_memory_ws_tickets.pop(k, None)

    saved_in_redis = await set_json(f"ws_ticket:{ticket}", claims, ttl_seconds=ttl)
    if not saved_in_redis:
        _in_memory_ws_tickets[ticket] = (now + ttl, dict(claims))


async def consume_ws_ticket(ticket: str) -> dict[str, Any] | None:
    """Atomically consume a single-use WebSocket auth ticket."""
    if not ticket:
        return None
    now = time.monotonic()
    mem_entry = _in_memory_ws_tickets.pop(ticket, None)
    if mem_entry is not None:
        exp, claims = mem_entry
        if exp > now:
            return claims
        return None

    if not _is_configured() or _in_backoff():
        return None

    settings = get_settings()
    redis_key = namespaced_key(f"ws_ticket:{ticket}")
    try:
        client = await _get_client()
        if client is None:
            return None
        # Atomic GETDEL on Redis 6.2+/Upstash; fallback to GET+DEL if needed
        try:
            raw = await asyncio.wait_for(
                client.getdel(redis_key),
                timeout=settings.redis_timeout_seconds,
            )
        except AttributeError:
            raw = await asyncio.wait_for(client.get(redis_key), timeout=settings.redis_timeout_seconds)
            if raw is not None:
                await asyncio.wait_for(client.delete(redis_key), timeout=settings.redis_timeout_seconds)
        _mark_healthy()
        if raw is None:
            return None
        return raw if isinstance(raw, dict) else json.loads(raw)
    except Exception as exc:
        _mark_failure(exc)
        return None


# --- Synchronous wrappers for worker-thread FastAPI routes/services ---

def sync_get_json(key: str) -> Any | None:
    settings = get_settings()
    ok, result = run_coro_sync(get_json(key), timeout=settings.redis_timeout_seconds)
    return result if ok else None


def sync_set_json(key: str, value: Any, ttl_seconds: int) -> bool:
    settings = get_settings()
    ok, result = run_coro_sync(set_json(key, value, ttl_seconds), timeout=settings.redis_timeout_seconds)
    return bool(ok and result)


def sync_invalidate_venue_caches(venue_id: str, vendor_ids: list[str] | None = None) -> None:
    settings = get_settings()
    run_coro_sync(
        invalidate_venue_caches(venue_id, vendor_ids=vendor_ids),
        timeout=settings.redis_timeout_seconds,
    )


def sync_invalidate_concession_caches(venue_id: str, vendor_ids: list[str]) -> None:
    settings = get_settings()
    run_coro_sync(
        invalidate_concession_caches(venue_id, vendor_ids),
        timeout=settings.redis_timeout_seconds,
    )


async def check_and_increment_ticket_issuance_limit(
    user_id: str,
    client_ip: str = "unknown",
) -> tuple[bool, int, int]:
    """Enforce per-user and per-IP ticket issuance rate limits in Redis with memory fallback."""
    settings = get_settings()
    user_limit = max(1, int(settings.ticket_issuance_rate_limit_requests))
    ip_limit = max(user_limit * 2, user_limit + 4)
    window = max(10, int(settings.ticket_issuance_rate_limit_window_seconds))
    user_hash = _hash_identifier(user_id)
    ip_hash = _hash_identifier(client_ip or "unknown")

    if _is_configured() and not _in_backoff():
        user_key = namespaced_key(f"ratelimit:ticket_issue:user:{user_hash}")
        ip_key = namespaced_key(f"ratelimit:ticket_issue:ip:{ip_hash}")
        try:
            client = await _get_client()
            if client is not None:
                user_count = int(
                    await asyncio.wait_for(client.incr(user_key), timeout=settings.redis_timeout_seconds)
                )
                if user_count == 1:
                    await asyncio.wait_for(client.expire(user_key, window), timeout=settings.redis_timeout_seconds)
                ip_count = int(
                    await asyncio.wait_for(client.incr(ip_key), timeout=settings.redis_timeout_seconds)
                )
                if ip_count == 1:
                    await asyncio.wait_for(client.expire(ip_key, window), timeout=settings.redis_timeout_seconds)
                _mark_healthy()
                allowed = (user_count <= user_limit) and (ip_count <= ip_limit)
                remaining = max(0, user_limit - user_count)
                return allowed, remaining, (0 if allowed else window)
        except Exception as exc:
            _mark_failure(exc)

    now = time.monotonic()
    user_bucket_key = f"user:{user_hash}"
    ip_bucket_key = f"ip:{ip_hash}"
    user_bucket = [ts for ts in _ticket_issue_rate_fallback.get(user_bucket_key, []) if now - ts < window]
    ip_bucket = [ts for ts in _ticket_issue_rate_fallback.get(ip_bucket_key, []) if now - ts < window]
    user_bucket.append(now)
    ip_bucket.append(now)
    _ticket_issue_rate_fallback[user_bucket_key] = user_bucket
    _ticket_issue_rate_fallback[ip_bucket_key] = ip_bucket

    allowed = (len(user_bucket) <= user_limit) and (len(ip_bucket) <= ip_limit)
    retry_after = 0
    if not allowed:
        oldest = user_bucket[0] if len(user_bucket) > user_limit else ip_bucket[0]
        retry_after = max(1, int(window - (now - oldest)))
    remaining = max(0, user_limit - len(user_bucket))
    return allowed, remaining, retry_after


def sync_check_ticket_issuance_limit(
    user_id: str,
    client_ip: str = "unknown",
) -> tuple[bool, int, int]:
    settings = get_settings()
    ok, result = run_coro_sync(
        check_and_increment_ticket_issuance_limit(user_id, client_ip),
        timeout=settings.redis_timeout_seconds,
    )
    if ok and isinstance(result, tuple):
        return result
    # Direct fallback if event loop bridge wasn't running yet
    now = time.monotonic()
    limit = max(1, int(settings.ticket_issuance_rate_limit_requests))
    window = max(10, int(settings.ticket_issuance_rate_limit_window_seconds))
    key = f"user:{_hash_identifier(user_id)}"
    bucket = [ts for ts in _ticket_issue_rate_fallback.get(key, []) if now - ts < window]
    bucket.append(now)
    _ticket_issue_rate_fallback[key] = bucket
    allowed = len(bucket) <= limit
    retry_after = max(1, int(window - (now - bucket[0]))) if not allowed else 0
    return allowed, max(0, limit - len(bucket)), retry_after


def sync_check_login_rate_limit(rate_key: str) -> bool | None:
    settings = get_settings()
    ok, result = run_coro_sync(check_login_rate_limit(rate_key), timeout=settings.redis_timeout_seconds)
    return result if ok else None


def sync_record_login_failure(rate_key: str) -> int | None:
    settings = get_settings()
    ok, result = run_coro_sync(record_login_failure(rate_key), timeout=settings.redis_timeout_seconds)
    return result if ok else None


def sync_reset_login_rate_limit(rate_key: str) -> None:
    settings = get_settings()
    run_coro_sync(reset_login_rate_limit(rate_key), timeout=settings.redis_timeout_seconds)


# --- Arena Buddy per-user rate limiting & single-use pending actions ---

async def check_and_increment_buddy_rate_limit(user_id: str) -> tuple[bool, int]:
    """Enforce per-user AI chat rate limit in Redis with safe in-memory fallback."""
    settings = get_settings()
    limit = max(1, int(settings.buddy_rate_limit_requests))
    window = max(5, int(settings.buddy_rate_limit_window_seconds))
    hashed = _hash_identifier(user_id)

    if _is_configured() and not _in_backoff():
        redis_key = namespaced_key(f"ratelimit:buddy:{hashed}")
        try:
            client = await _get_client()
            if client is not None:
                count = int(
                    await asyncio.wait_for(client.incr(redis_key), timeout=settings.redis_timeout_seconds)
                )
                if count == 1:
                    await asyncio.wait_for(
                        client.expire(redis_key, window),
                        timeout=settings.redis_timeout_seconds,
                    )
                _mark_healthy()
                return (count <= limit), max(0, limit - count)
        except Exception as exc:
            _mark_failure(exc)

    now = time.monotonic()
    bucket = [ts for ts in _buddy_rate_fallback.get(hashed, []) if now - ts < window]
    bucket.append(now)
    _buddy_rate_fallback[hashed] = bucket
    count = len(bucket)
    return (count <= limit), max(0, limit - count)


def can_persist_secure_actions() -> bool:
    """Transactional AI confirmation requires active Redis storage for TTL & replay safety."""
    return _is_configured() and not _in_backoff()


async def store_buddy_action(
    action_id: str,
    payload: dict[str, Any],
    ttl_seconds: int | None = None,
) -> bool:
    """Persist pending AI action exclusively in Redis with bounded TTL (no unsafe fallback)."""
    if not _is_configured() or _in_backoff():
        return False
    settings = get_settings()
    ttl = max(30, int(ttl_seconds or settings.buddy_action_ttl_seconds))
    return await set_json(f"buddy_action:{action_id}", payload, ttl_seconds=ttl)


async def get_buddy_action(action_id: str) -> dict[str, Any] | None:
    """Read pending AI action without consuming it (used for ownership check)."""
    if not action_id or not _is_configured() or _in_backoff():
        return None
    data = await get_json(f"buddy_action:{action_id}")
    return data if isinstance(data, dict) else None


async def consume_buddy_action(action_id: str) -> dict[str, Any] | None:
    """Atomically retrieve and delete pending AI action to enforce single-use replay protection."""
    if not action_id or not _is_configured() or _in_backoff():
        return None
    settings = get_settings()
    redis_key = namespaced_key(f"buddy_action:{action_id}")
    try:
        client = await _get_client()
        if client is None:
            return None
        try:
            raw = await asyncio.wait_for(
                client.getdel(redis_key),
                timeout=settings.redis_timeout_seconds,
            )
        except AttributeError:
            raw = await asyncio.wait_for(client.get(redis_key), timeout=settings.redis_timeout_seconds)
            if raw is not None:
                await asyncio.wait_for(client.delete(redis_key), timeout=settings.redis_timeout_seconds)
        _mark_healthy()
        if raw is None:
            return None
        return raw if isinstance(raw, dict) else json.loads(raw)
    except Exception as exc:
        _mark_failure(exc)
        return None


async def delete_buddy_action(action_id: str) -> bool:
    """Delete pending AI action when cancelled."""
    if not action_id or not _is_configured() or _in_backoff():
        return False
    return (await delete_keys(f"buddy_action:{action_id}")) > 0
