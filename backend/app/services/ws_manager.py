"""Single-process authenticated WebSocket connection and event manager.

Note: This manager maintains WebSocket connections in-process for single-worker
hackathon deployments. Multi-worker deployments would require Redis Pub/Sub fan-out.
"""
import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import re
from typing import Any
import uuid
from fastapi import WebSocket

logger = logging.getLogger("arena360.ws")

VENUE_ID_PATTERN = re.compile(r"^[a-z0-9-]{2,64}$")

PUBLIC_VENUE_EVENTS = frozenset(
    {
        "gate.telemetry_updated",
        "gate.congestion_changed",
        "shuttle.availability_changed",
        "parking.occupancy_changed",
        "menu.availability_changed",
    }
)
STAFF_ALERT_EVENTS = frozenset({"gate.alert_created", "ticket.validated"})
ORDER_EVENTS = frozenset(
    {"order.created", "order.status_changed", "order.ready", "runner.assigned"}
)
RESERVATION_EVENTS = frozenset({"shuttle.reservation_created", "shuttle.reservation_cancelled"})


@dataclass
class ClientConnection:
    connection_id: str
    websocket: WebSocket
    user_id: str
    role: str
    venue_id: str
    scoped_venue_id: str
    vendor_id: str | None
    runner_id: str | None
    connected_at: datetime
    last_seen: datetime


class WebSocketEventManager:
    """Thread/task-safe single-process manager for authenticated venue WebSockets."""

    def __init__(self, max_dedup_ids: int = 1000) -> None:
        self._connections: dict[str, ClientConnection] = {}
        self._lock = asyncio.Lock()
        self._recent_event_ids: deque[str] = deque(maxlen=max_dedup_ids)
        self._recent_event_set: set[str] = set()

    async def register(
        self,
        *,
        websocket: WebSocket,
        claims: dict[str, Any],
        venue_id: str,
    ) -> ClientConnection:
        now = datetime.now(timezone.utc)
        conn = ClientConnection(
            connection_id=uuid.uuid4().hex,
            websocket=websocket,
            user_id=str(claims["user_id"]),
            role=str(claims["role"]),
            venue_id=venue_id,
            scoped_venue_id=str(claims["scoped_venue_id"]),
            vendor_id=claims.get("vendor_id"),
            runner_id=claims.get("runner_id"),
            connected_at=now,
            last_seen=now,
        )
        async with self._lock:
            self._connections[conn.connection_id] = conn
        return conn

    async def unregister(self, connection_id: str) -> None:
        async with self._lock:
            self._connections.pop(connection_id, None)

    async def update_subscription(self, connection_id: str, new_venue_id: str) -> tuple[bool, str]:
        if not VENUE_ID_PATTERN.match(new_venue_id):
            return False, "Invalid venue identifier."
        async with self._lock:
            conn = self._connections.get(connection_id)
            if conn is None:
                return False, "Connection not found."
            if conn.role != "visitor" and new_venue_id != conn.scoped_venue_id:
                return False, "Staff accounts may only subscribe to their assigned venue."
            conn.venue_id = new_venue_id
            conn.last_seen = datetime.now(timezone.utc)
            return True, new_venue_id

    async def touch(self, connection_id: str) -> None:
        async with self._lock:
            conn = self._connections.get(connection_id)
            if conn is not None:
                conn.last_seen = datetime.now(timezone.utc)

    def _remember_event(self, event_id: str) -> bool:
        """Return False if event_id was already broadcast recently."""
        if event_id in self._recent_event_set:
            return False
        if len(self._recent_event_ids) == self._recent_event_ids.maxlen and self._recent_event_ids:
            evicted = self._recent_event_ids.popleft()
            self._recent_event_set.discard(evicted)
        self._recent_event_ids.append(event_id)
        self._recent_event_set.add(event_id)
        return True

    def is_authorized_recipient(
        self,
        conn: ClientConnection,
        *,
        event_type: str,
        venue_id: str,
        target_user_id: str | None = None,
        target_vendor_id: str | None = None,
        target_runner_id: str | None = None,
    ) -> bool:
        if conn.venue_id != venue_id:
            return False

        # Defense in depth: staff accounts can never receive events from another venue.
        if conn.role != "visitor" and conn.scoped_venue_id != venue_id:
            return False

        if event_type in PUBLIC_VENUE_EVENTS:
            return True

        if event_type in STAFF_ALERT_EVENTS:
            return conn.role in ("admin", "gate_staff")

        if event_type in ORDER_EVENTS:
            if conn.role == "admin":
                return True
            if conn.role == "vendor":
                return bool(conn.vendor_id and target_vendor_id and conn.vendor_id == target_vendor_id)
            if conn.role == "runner":
                return bool(conn.runner_id and target_runner_id and conn.runner_id == target_runner_id)
            if conn.role == "visitor":
                return bool(target_user_id and conn.user_id == target_user_id)
            return False

        if event_type in RESERVATION_EVENTS:
            if conn.role == "admin":
                return True
            if conn.role == "visitor":
                return bool(target_user_id and conn.user_id == target_user_id)
            return False

        return conn.role == "admin"

    async def broadcast_event(
        self,
        *,
        event_id: str,
        event_type: str,
        venue_id: str,
        payload: dict[str, Any],
        target_user_id: str | None = None,
        target_vendor_id: str | None = None,
        target_runner_id: str | None = None,
        timestamp: str | None = None,
    ) -> int:
        async with self._lock:
            if not self._remember_event(event_id):
                return 0
            recipients = [
                conn
                for conn in self._connections.values()
                if self.is_authorized_recipient(
                    conn,
                    event_type=event_type,
                    venue_id=venue_id,
                    target_user_id=target_user_id,
                    target_vendor_id=target_vendor_id,
                    target_runner_id=target_runner_id,
                )
            ]

        if not recipients:
            return 0

        envelope = {
            "type": "event",
            "event_id": event_id,
            "event_type": event_type,
            "venue_id": venue_id,
            "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }

        delivered = 0
        stale_ids: list[str] = []
        for conn in recipients:
            try:
                await conn.websocket.send_json(envelope)
                delivered += 1
            except Exception:
                stale_ids.append(conn.connection_id)

        if stale_ids:
            async with self._lock:
                for conn_id in stale_ids:
                    self._connections.pop(conn_id, None)

        return delivered

    async def close_all(self) -> None:
        async with self._lock:
            conns = list(self._connections.values())
            self._connections.clear()
        for conn in conns:
            try:
                await conn.websocket.close(code=1001)
            except Exception:
                pass

    def get_status(self) -> dict[str, Any]:
        return {
            "status": "active",
            "mode": "single_process",
            "active_connections": len(self._connections),
            "tracked_recent_events": len(self._recent_event_ids),
            "multi_worker_limitation": "Single-process event delivery; horizontal scaling requires Redis Pub/Sub.",
        }


ws_manager = WebSocketEventManager()
