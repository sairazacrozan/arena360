"""Authenticated WebSocket ticket exchange and live venue stream endpoint."""
import asyncio
from datetime import datetime, timezone
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel

from app.config import get_settings
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import redis_service
from app.services.ws_manager import VENUE_ID_PATTERN, ws_manager

router = APIRouter(prefix="/api", tags=["realtime"])

WS_HEARTBEAT_SECONDS = 25.0


class WebSocketTicketResponse(BaseModel):
    ticket: str
    expires_in_seconds: int
    role: str
    scoped_venue_id: str


@router.post("/ws/ticket", response_model=WebSocketTicketResponse)
async def issue_websocket_ticket(
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> WebSocketTicketResponse:
    """Exchange a valid Bearer JWT for a short-lived single-use WebSocket ticket."""
    settings = get_settings()
    ticket = secrets.token_urlsafe(24)
    claims = {
        "user_id": actor.user_id,
        "role": actor.role,
        "scoped_venue_id": actor.venue_id,
        "vendor_id": actor.vendor_id,
        "runner_id": actor.runner_id,
    }
    await redis_service.store_ws_ticket(ticket, claims, settings.ws_ticket_ttl_seconds)

    return WebSocketTicketResponse(
        ticket=ticket,
        expires_in_seconds=settings.ws_ticket_ttl_seconds,
        role=actor.role,
        scoped_venue_id=actor.venue_id,
    )


@router.websocket("/ws")
async def websocket_stream(
    websocket: WebSocket,
    ticket: str = Query(default="", min_length=1, max_length=128),
    venue_id: str | None = Query(default=None, max_length=64),
) -> None:
    """Authenticated WebSocket stream with venue-scoped and user-scoped event filtering."""
    claims = await redis_service.consume_ws_ticket(ticket)
    if claims is None:
        await websocket.close(code=4401, reason="Invalid or expired WebSocket ticket.")
        return

    role = str(claims.get("role", ""))
    scoped_venue_id = str(claims.get("scoped_venue_id", ""))
    requested_venue = venue_id.strip() if venue_id else scoped_venue_id

    if not VENUE_ID_PATTERN.match(requested_venue):
        await websocket.close(code=4400, reason="Invalid venue identifier.")
        return

    if role != "visitor" and requested_venue != scoped_venue_id:
        await websocket.close(code=4403, reason="Staff accounts cannot subscribe to another venue.")
        return

    await websocket.accept()
    conn = await ws_manager.register(
        websocket=websocket,
        claims=claims,
        venue_id=requested_venue,
    )

    try:
        await websocket.send_json(
            {
                "type": "connected",
                "connection_id": conn.connection_id,
                "venue_id": conn.venue_id,
                "role": conn.role,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        while True:
            try:
                message = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=WS_HEARTBEAT_SECONDS,
                )
            except asyncio.TimeoutError:
                await websocket.send_json(
                    {
                        "type": "heartbeat",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                await ws_manager.touch(conn.connection_id)
                continue

            if not isinstance(message, dict):
                continue

            msg_type = str(message.get("type", "")).lower()
            if msg_type == "ping":
                await ws_manager.touch(conn.connection_id)
                await websocket.send_json(
                    {
                        "type": "pong",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            elif msg_type == "subscribe":
                next_venue = str(message.get("venue_id", "")).strip()
                ok, detail = await ws_manager.update_subscription(conn.connection_id, next_venue)
                if ok:
                    await websocket.send_json(
                        {
                            "type": "subscribed",
                            "venue_id": detail,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                else:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "FORBIDDEN_VENUE",
                            "detail": detail,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await ws_manager.unregister(conn.connection_id)
