import asyncio
from datetime import datetime, timezone
from pathlib import Path
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, PyMongoError
import pytest
from starlette.websockets import WebSocketDisconnect

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.services import mongo_service, redis_service
from app.services.auth_service import reset_login_rate_limiter
from app.services.gateflow_service import get_venue_gateflow
from app.services.venue_service import list_venues

BACKEND_DIR = Path(__file__).resolve().parent.parent


class FakeAsyncRedis:
    """In-memory async mock mirroring Upstash Redis methods used by ARENA360."""

    def __init__(self, fail_mode: bool = False) -> None:
        self.store: dict[str, str] = {}
        self.ttls: dict[str, int] = {}
        self.fail_mode = fail_mode
        self.get_calls = 0
        self.set_calls = 0

    def _maybe_fail(self) -> None:
        if self.fail_mode:
            raise TimeoutError("Simulated Redis timeout")

    async def ping(self) -> str:
        self._maybe_fail()
        return "PONG"

    async def get(self, key: str):
        self._maybe_fail()
        self.get_calls += 1
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None):
        self._maybe_fail()
        self.set_calls += 1
        self.store[key] = value
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def delete(self, *keys: str) -> int:
        self._maybe_fail()
        removed = 0
        for key in keys:
            if key in self.store:
                del self.store[key]
                removed += 1
            self.ttls.pop(key, None)
        return removed

    async def incr(self, key: str) -> int:
        self._maybe_fail()
        next_val = int(self.store.get(key, "0")) + 1
        self.store[key] = str(next_val)
        return next_val

    async def expire(self, key: str, ttl: int) -> bool:
        self._maybe_fail()
        self.ttls[key] = ttl
        return True

    async def getdel(self, key: str):
        self._maybe_fail()
        val = self.store.pop(key, None)
        self.ttls.pop(key, None)
        return val

    async def close(self) -> None:
        return None


class FakeMongoCollection:
    def __init__(self, name: str, db_ref: "FakeMongoDb") -> None:
        self.name = name
        self.db_ref = db_ref
        self.docs: list[dict] = []
        self.indexes: list[dict] = []

    async def create_index(self, keys, **kwargs):
        self.db_ref._maybe_fail()
        self.indexes.append({"keys": keys, **kwargs})
        return kwargs.get("name", "idx")

    async def insert_one(self, doc: dict):
        self.db_ref._maybe_fail()
        event_id = doc.get("event_id")
        if event_id and any(d.get("event_id") == event_id for d in self.docs):
            raise DuplicateKeyError(f"Duplicate event_id: {event_id}")
        self.docs.append(dict(doc))
        return True


class FakeMongoDb:
    def __init__(self, fail_mode: bool = False) -> None:
        self.fail_mode = fail_mode
        self.collections: dict[str, FakeMongoCollection] = {}

    def _maybe_fail(self) -> None:
        if self.fail_mode:
            raise PyMongoError("Simulated MongoDB outage")

    def __getitem__(self, name: str) -> FakeMongoCollection:
        if name not in self.collections:
            self.collections[name] = FakeMongoCollection(name, self)
        return self.collections[name]

    async def list_collection_names(self) -> list[str]:
        self._maybe_fail()
        return list(self.collections.keys())

    async def create_collection(self, name: str):
        self._maybe_fail()
        _ = self[name]
        return self[name]

    async def command(self, name: str) -> dict:
        self._maybe_fail()
        if name == "ping":
            return {"ok": 1.0}
        return {"ok": 1.0}


def _client_for(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory

    def _override_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    return TestClient(app)


def _login(client: TestClient, email: str, password: str = "TestDemoPass!123") -> tuple[str, dict]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    return body["access_token"], body["user"]


def _drain_until_event(ws, target_event_type: str, max_frames: int = 8) -> dict:
    for _ in range(max_frames):
        frame = ws.receive_json()
        if frame.get("type") == "event" and frame.get("event_type") == target_event_type:
            return frame
    raise AssertionError(f"Did not receive WebSocket event '{target_event_type}' within {max_frames} frames")


def test_redis_caching_namespacing_and_invalidation(seeded_session_factory, monkeypatch):
    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "true")
    get_settings.cache_clear()
    fake_redis = FakeAsyncRedis()
    redis_service.set_redis_client_for_tests(fake_redis)

    try:
        with _client_for(seeded_session_factory) as client:
            res1 = client.get("/api/venues")
            assert res1.status_code == 200
            assert any(k.startswith("arena360:") and k.endswith(":venues:list") for k in fake_redis.store)

            # Cached second read should hit fake_redis without DB errors
            before_gets = fake_redis.get_calls
            res2 = client.get("/api/venues")
            assert res2.status_code == 200
            assert len(res2.json()) == 5
            assert fake_redis.get_calls > before_gets

            # Public GateFlow response is cached cleanly
            gf1 = client.get("/api/venues/kaveri-arena/gateflow")
            assert gf1.status_code == 200
            gateflow_key = next(
                (k for k in fake_redis.store if k.endswith(":gateflow:kaveri-arena:public")),
                None,
            )
            assert gateflow_key is not None

            # Admin mutation invalidates venue & GateFlow caches
            gate_id = gf1.json()["gates"][0]["id"]
            admin_token, _ = _login(client, "admin.kaveri@arena360.demo")
            patch_res = client.patch(
                f"/api/admin/gates/{gate_id}",
                json={"queue_length": 44, "mark_telemetry_fresh": True},
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert patch_res.status_code == 200
            assert gateflow_key not in fake_redis.store
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_login_rate_limiting_redis_and_local_fallback(seeded_session_factory):
    reset_login_rate_limiter()
    fake_redis = FakeAsyncRedis()
    redis_service.set_redis_client_for_tests(fake_redis)

    try:
        with _client_for(seeded_session_factory) as client:
            for _ in range(5):
                bad = client.post(
                    "/api/auth/login",
                    json={"email": "visitor.kaveri@arena360.demo", "password": "WrongPassword!"},
                )
                assert bad.status_code == 401

            blocked = client.post(
                "/api/auth/login",
                json={"email": "visitor.kaveri@arena360.demo", "password": "TestDemoPass!123"},
            )
            assert blocked.status_code == 429

            # Simulate Redis outage; fallback limiter must still protect another email
            fake_redis.fail_mode = True
            for _ in range(5):
                bad2 = client.post(
                    "/api/auth/login",
                    json={"email": "visitor.neela@arena360.demo", "password": "WrongPassword!"},
                )
                assert bad2.status_code == 401

            blocked2 = client.post(
                "/api/auth/login",
                json={"email": "visitor.neela@arena360.demo", "password": "TestDemoPass!123"},
            )
            assert blocked2.status_code == 429
    finally:
        app.dependency_overrides.clear()
        reset_login_rate_limiter()


def test_mongo_event_sanitization_deduplication_and_failure_resilience(seeded_session_factory):
    fake_db = FakeMongoDb()
    mongo_service.set_mongo_db_for_tests(fake_db)

    async def _run_mongo_checks():
        assert await mongo_service.ensure_indexes() is True
        for col in (
            mongo_service.COLLECTION_OPERATIONAL_EVENTS,
            mongo_service.COLLECTION_GATE_TELEMETRY,
            mongo_service.COLLECTION_ORDER_EVENTS,
            mongo_service.COLLECTION_TRANSPORT_EVENTS,
        ):
            assert any(idx.get("unique") is True and idx["keys"] == "event_id" for idx in fake_db[col].indexes)

        assert any(
            idx.get("expireAfterSeconds") == 0
            for idx in fake_db[mongo_service.COLLECTION_GATE_TELEMETRY].indexes
        )

        # First insert succeeds and strips sensitive keys
        inserted = await mongo_service.record_event(
            event_id="evt-unique-001",
            event_type="order.created",
            venue_id="kaveri-arena",
            entity_id="ord-1",
            entity_type="order",
            source="seatserve",
            metadata={
                "order_ref": "A360-TEST",
                "password": "leaked",
                "qr_token": "secret-qr",
                "nested": {"access_token": "secret-jwt", "total_inr": 250},
            },
        )
        assert inserted is True
        stored_meta = fake_db[mongo_service.COLLECTION_OPERATIONAL_EVENTS].docs[0]["metadata"]
        assert "password" not in stored_meta
        assert "qr_token" not in stored_meta
        assert "access_token" not in stored_meta["nested"]
        assert stored_meta["nested"]["total_inr"] == 250

        # Duplicate event_id is deduplicated cleanly
        dup = await mongo_service.record_event(
            event_id="evt-unique-001",
            event_type="order.created",
            venue_id="kaveri-arena",
            entity_id="ord-1",
            entity_type="order",
            source="seatserve",
            metadata={"order_ref": "A360-TEST"},
        )
        assert dup is False
        assert len(fake_db[mongo_service.COLLECTION_OPERATIONAL_EVENTS].docs) == 1

    asyncio.run(_run_mongo_checks())

    # Simulate MongoDB outage: PostgreSQL order creation & ticket validation must still succeed!
    broken_db = FakeMongoDb(fail_mode=True)
    mongo_service.set_mongo_db_for_tests(broken_db)
    try:
        with _client_for(seeded_session_factory) as client:
            visitor_token, visitor_user = _login(client, "visitor.kaveri@arena360.demo")
            vendor_id = client.get("/api/venues/kaveri-arena/vendors").json()["vendors"][0]["id"]
            item_id = client.get(f"/api/vendors/{vendor_id}/menu").json()["items"][0]["id"]
            loc_id = client.get("/api/venues/kaveri-arena/delivery-locations").json()["delivery_locations"][0]["id"]
            order_resp = client.post(
                "/api/orders",
                json={
                    "venue_id": "kaveri-arena",
                    "vendor_id": vendor_id,
                    "user_id": visitor_user["id"],
                    "delivery_location_id": loc_id,
                    "delivery_mode": "immediate",
                    "items": [{"menu_item_id": item_id, "quantity": 1}],
                },
                headers={"Authorization": f"Bearer {visitor_token}"},
            )
            assert order_resp.status_code == 201, order_resp.text
            health = client.get("/health").json()
            assert health["status"] == "ok"
            assert health["database"] == "connected"
            assert health["services"]["mongodb"]["status"] == "unavailable"
    finally:
        app.dependency_overrides.clear()


def test_websocket_auth_venue_isolation_and_live_event_delivery(seeded_session_factory, monkeypatch):
    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "true")
    get_settings.cache_clear()
    fake_redis = FakeAsyncRedis()
    fake_mongo = FakeMongoDb()
    redis_service.set_redis_client_for_tests(fake_redis)
    mongo_service.set_mongo_db_for_tests(fake_mongo)

    try:
        with _client_for(seeded_session_factory) as client:
            # 1. Unauthenticated ticket call rejected
            assert client.post("/api/ws/ticket").status_code == 401

            visitor_token, visitor_user = _login(client, "visitor.kaveri@arena360.demo")
            other_visitor_token, _ = _login(client, "visitor.neela@arena360.demo")
            vendor_token, vendor_user = _login(client, "vendor.v-st-1@arena360.demo")
            admin_token, _ = _login(client, "admin.kaveri@arena360.demo")
            neela_admin_token, _ = _login(client, "admin.neela@arena360.demo")
            vendor_id = vendor_user["vendor_id"]
            item_id = client.get(f"/api/vendors/{vendor_id}/menu").json()["items"][0]["id"]
            loc_id = client.get("/api/venues/kaveri-arena/delivery-locations").json()["delivery_locations"][0]["id"]
            gate_id = client.get("/api/venues/kaveri-arena/gates").json()["gates"][0]["id"]
            shuttle_id = next(
                s["id"]
                for s in client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
                if s["is_bookable"] and s["seats_remaining"] >= 2
            )

            # 2. Invalid/missing ticket cannot connect to WS
            with pytest.raises(WebSocketDisconnect) as exc_info:
                with client.websocket_connect("/api/ws?ticket=invalid-ticket&venue_id=kaveri-arena"):
                    pass
            assert exc_info.value.code == 4401

            # 3. Single-use ticket cannot be reused; cross-venue staff subscription is blocked
            staff_ticket = client.post(
                "/api/ws/ticket",
                headers={"Authorization": f"Bearer {neela_admin_token}"},
            ).json()["ticket"]
            with pytest.raises(WebSocketDisconnect) as exc_cross:
                with client.websocket_connect(
                    f"/api/ws?ticket={staff_ticket}&venue_id=kaveri-arena"
                ):
                    pass
            assert exc_cross.value.code == 4403

            # Ticket already consumed above cannot be reused even on its own venue
            with pytest.raises(WebSocketDisconnect) as exc_reuse:
                with client.websocket_connect(
                    f"/api/ws?ticket={staff_ticket}&venue_id=neela-lagoon"
                ):
                    pass
            assert exc_reuse.value.code == 4401

            # 4. Issue valid tickets and connect Visitor (kaveri), Other Visitor (kaveri), Vendor (kaveri), Admin (kaveri)
            t_vis = client.post(
                "/api/ws/ticket", headers={"Authorization": f"Bearer {visitor_token}"}
            ).json()["ticket"]
            t_other = client.post(
                "/api/ws/ticket", headers={"Authorization": f"Bearer {other_visitor_token}"}
            ).json()["ticket"]
            t_ven = client.post(
                "/api/ws/ticket", headers={"Authorization": f"Bearer {vendor_token}"}
            ).json()["ticket"]
            t_adm = client.post(
                "/api/ws/ticket", headers={"Authorization": f"Bearer {admin_token}"}
            ).json()["ticket"]

            with (
                client.websocket_connect(f"/api/ws?ticket={t_vis}&venue_id=kaveri-arena") as ws_vis,
                client.websocket_connect(f"/api/ws?ticket={t_other}&venue_id=kaveri-arena") as ws_other,
                client.websocket_connect(f"/api/ws?ticket={t_ven}&venue_id=kaveri-arena") as ws_ven,
                client.websocket_connect(f"/api/ws?ticket={t_adm}&venue_id=kaveri-arena") as ws_adm,
            ):
                assert ws_vis.receive_json()["type"] == "connected"
                assert ws_other.receive_json()["type"] == "connected"
                assert ws_ven.receive_json()["type"] == "connected"
                assert ws_adm.receive_json()["type"] == "connected"

                # Heartbeat ping/pong
                ws_vis.send_json({"type": "ping"})
                assert ws_vis.receive_json()["type"] == "pong"

                # Staff cannot switch venue dynamically over open socket
                ws_adm.send_json({"type": "subscribe", "venue_id": "neela-lagoon"})
                err_frame = ws_adm.receive_json()
                assert err_frame["type"] == "error"
                assert err_frame["code"] == "FORBIDDEN_VENUE"

                # 5. Order creation -> Vendor & Visitor & Admin receive order.created; Other visitor MUST NOT
                order_resp = client.post(
                    "/api/orders",
                    json={
                        "venue_id": "kaveri-arena",
                        "vendor_id": vendor_id,
                        "user_id": visitor_user["id"],
                        "delivery_location_id": loc_id,
                        "delivery_mode": "immediate",
                        "items": [{"menu_item_id": item_id, "quantity": 1}],
                    },
                    headers={"Authorization": f"Bearer {visitor_token}"},
                )
                assert order_resp.status_code == 201
                order_id = order_resp.json()["id"]

                ven_ev = _drain_until_event(ws_ven, "order.created")
                vis_ev = _drain_until_event(ws_vis, "order.created")
                adm_ev = _drain_until_event(ws_adm, "order.created")
                assert ven_ev["payload"]["order_id"] == order_id
                assert vis_ev["payload"]["order_id"] == order_id
                assert adm_ev["payload"]["order_id"] == order_id

                # Vendor updates status -> Visitor receives order.status_changed live
                status_resp = client.patch(
                    f"/api/vendors/{vendor_id}/orders/{order_id}/status",
                    json={"status": "accepted"},
                    headers={"Authorization": f"Bearer {vendor_token}"},
                )
                assert status_resp.status_code == 200
                status_ev = _drain_until_event(ws_vis, "order.status_changed")
                assert status_ev["payload"]["status"] == "accepted"

                # 6. Admin surges queue -> Visitor & Admin receive gate.telemetry_updated live
                sim_resp = client.post(
                    "/api/admin/venues/kaveri-arena/simulate-queues",
                    json={"action": "crowd_surge", "gate_id": gate_id, "surge_guests": 120},
                    headers={"Authorization": f"Bearer {admin_token}"},
                )
                assert sim_resp.status_code == 200
                gate_ev_vis = _drain_until_event(ws_vis, "gate.telemetry_updated")
                assert gate_ev_vis["venue_id"] == "kaveri-arena"
                _drain_until_event(ws_adm, "gate.telemetry_updated")

                # 7. Shuttle reservation -> Public shuttle.availability_changed reaches other visitor,
                #    while private reservation stays isolated to owning visitor + admin!
                sh_res = client.post(
                    "/api/shuttle-reservations",
                    json={
                        "venue_id": "kaveri-arena",
                        "shuttle_id": shuttle_id,
                        "seats_reserved": 2,
                    },
                    headers={"Authorization": f"Bearer {visitor_token}"},
                )
                assert sh_res.status_code == 201
                sh_id = sh_res.json()["id"]

                avail_other = _drain_until_event(ws_other, "shuttle.availability_changed")
                assert avail_other["payload"]["shuttle_id"] == shuttle_id
                # Verify other_visitor NEVER got visitor's private order.created or shuttle.reservation_created
                ws_other.send_json({"type": "ping"})
                next_for_other = ws_other.receive_json()
                assert next_for_other["type"] == "pong", (
                    f"Other visitor should not receive private events, got {next_for_other}"
                )

                _drain_until_event(ws_vis, "shuttle.reservation_created")

                # Cancel shuttle -> availability restored event emitted
                cancel_res = client.post(
                    f"/api/shuttle-reservations/{sh_id}/cancel",
                    headers={"Authorization": f"Bearer {visitor_token}"},
                )
                assert cancel_res.status_code == 200
                avail_restored = _drain_until_event(ws_other, "shuttle.availability_changed")
                assert avail_restored["payload"]["seats_remaining"] > avail_other["payload"]["seats_remaining"]

            # Verify MongoDB recorded sanitized order, gate, and transport events
            assert len(fake_mongo[mongo_service.COLLECTION_ORDER_EVENTS].docs) >= 2
            assert len(fake_mongo[mongo_service.COLLECTION_GATE_TELEMETRY].docs) >= 1
            assert len(fake_mongo[mongo_service.COLLECTION_TRANSPORT_EVENTS].docs) >= 2
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


@pytest.mark.integration
def test_live_upstash_redis_connectivity_from_env():
    """Verify configured Upstash Redis REST connectivity safely without exposing credentials."""
    env_map = dotenv_values(BACKEND_DIR / ".env")
    url = env_map.get("UPSTASH_REDIS_REST_URL")
    token = env_map.get("UPSTASH_REDIS_REST_TOKEN")
    assert url and token, "Expected UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN in backend/.env"

    from upstash_redis.asyncio import Redis

    async def _check():
        client = Redis(url=url, token=token, rest_retries=1)
        try:
            assert str(await asyncio.wait_for(client.ping(), timeout=5.0)).upper() == "PONG"
            test_key = f"arena360:test:healthcheck:{int(datetime.now(timezone.utc).timestamp())}"
            await asyncio.wait_for(client.set(test_key, "ok", ex=30), timeout=5.0)
            assert await asyncio.wait_for(client.get(test_key), timeout=5.0) == "ok"
            await asyncio.wait_for(client.delete(test_key), timeout=5.0)
        finally:
            await client.close()

    asyncio.run(_check())


@pytest.mark.integration
def test_live_mongodb_atlas_connectivity_from_env():
    """Verify configured MongoDB Atlas connectivity & index creation without exposing credentials."""
    env_map = dotenv_values(BACKEND_DIR / ".env")
    uri = env_map.get("MONGODB_URI")
    db_name = env_map.get("MONGODB_DATABASE", "arena360_events")
    assert uri, "Expected MONGODB_URI in backend/.env"

    from pymongo import AsyncMongoClient

    async def _check():
        client = AsyncMongoClient(
            uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
            socketTimeoutMS=5000,
        )
        try:
            db = client[db_name]
            mongo_service.set_mongo_db_for_tests(db)
            ok = await mongo_service.ensure_indexes()
            assert ok is True, "MongoDB Atlas authentication or connectivity failed; verify MONGODB_URI in backend/.env"
            cols = await db.list_collection_names()
            for expected in mongo_service.ALL_COLLECTIONS:
                assert expected in cols
        finally:
            mongo_service.reset_mongo_state()
            await client.close()

    asyncio.run(_check())
