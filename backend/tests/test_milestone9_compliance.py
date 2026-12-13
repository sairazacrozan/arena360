"""Milestone 9 compliance regression tests (Security Policy, Find My Car, Stock Caching, Anti-Abuse, Throughput, Outbox, Buddy)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models import MenuItem, OutboxEvent, ParkingPin, Ticket
from app.services import (
    auth_service,
    mongo_service,
    redis_service,
)
from app.services.buddy_fallback_service import FALLBACK_PROVIDER_NOTICE
from app.services.gemini_provider import GeminiTurnResult, set_gemini_provider_for_tests


class _MemAsyncRedis:
    """In-memory Upstash Async Redis stand-in verifying caching, TTLs, and rate limits."""

    def __init__(self, fail: bool = False) -> None:
        self.store: dict[str, object] = {}
        self.ttls: dict[str, int] = {}
        self.fail = fail

    def _err(self):
        if self.fail:
            raise ConnectionError("Simulated Redis outage")

    async def ping(self):
        self._err()
        return True

    async def get(self, key: str):
        self._err()
        return self.store.get(key)

    async def set(self, key: str, value, ex: int | None = None):
        self._err()
        self.store[key] = value
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def getdel(self, key: str):
        self._err()
        return self.store.pop(key, None)

    async def delete(self, *keys: str) -> int:
        self._err()
        removed = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                removed += 1
        return removed

    async def incr(self, key: str) -> int:
        self._err()
        val = int(self.store.get(key, 0)) + 1
        self.store[key] = val
        return val

    async def expire(self, key: str, seconds: int) -> bool:
        self._err()
        self.ttls[key] = seconds
        return True


class _FakeMongoCol:
    def __init__(self) -> None:
        self.docs: list[dict] = []

    async def create_index(self, *args, **kwargs):
        return "ok"

    async def insert_one(self, doc: dict):
        self.docs.append(doc)
        return {"ok": 1}

    async def find_one(self, filt: dict):
        return None

    async def update_one(self, *args, **kwargs):
        return {"ok": 1}


class _FakeMongoDb:
    def __init__(self) -> None:
        self.cols: dict[str, _FakeMongoCol] = {}

    def __getitem__(self, name: str) -> _FakeMongoCol:
        if name not in self.cols:
            self.cols[name] = _FakeMongoCol()
        return self.cols[name]

    async def command(self, name: str):
        return {"ok": 1}

    async def list_collection_names(self):
        return list(self.cols.keys())


@pytest.fixture()
def client_m9(seeded_session_factory, monkeypatch):
    TestingSessionLocal, _ = seeded_session_factory
    auth_service.reset_login_rate_limiter()
    redis_service.reset_redis_state()
    set_gemini_provider_for_tests(None)

    fake_redis = _MemAsyncRedis()
    fake_mongo = _FakeMongoDb()
    redis_service.set_redis_client_for_tests(fake_redis)
    mongo_service.set_mongo_db_for_tests(fake_mongo)

    settings = get_settings()
    monkeypatch.setattr(settings, "enable_demo_mutations", True)
    monkeypatch.setattr(settings, "ticket_issuance_rate_limit_requests", 4)
    monkeypatch.setattr(settings, "ticket_issuance_rate_limit_window_seconds", 120)
    monkeypatch.setattr(settings, "redis_concession_cache_ttl_seconds", 20)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal, fake_redis, fake_mongo, settings
    app.dependency_overrides.clear()
    set_gemini_provider_for_tests(None)
    redis_service.reset_redis_state()
    mongo_service.reset_mongo_state()
    auth_service.reset_login_rate_limiter()


def _login(client: TestClient, email: str) -> tuple[str, dict]:
    res = client.post("/api/auth/login", json={"email": email, "password": "TestDemoPass!123"})
    assert res.status_code == 200, res.text
    body = res.json()
    return body["access_token"], body["user"]


def _bearer(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


@pytest.mark.api
def test_security_policies_all_five_venues_and_buddy_consistency(client_m9):
    client, _sf, _redis, _mongo, _settings = client_m9
    venue_ids = ["kaveri-arena", "neela-lagoon", "aravalli-park", "bayview-resort", "deccan-pavilion"]
    for vid in venue_ids:
        res = client.get(f"/api/venues/{vid}/security-policy")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["venue_id"] == vid
        assert data["is_demo_policy"] is True
        assert len(data["permitted_items"]) >= 3
        assert len(data["prohibited_items"]) >= 3
        assert len(data["checklist_items"]) >= 3

    # Clear-bag required at stadium/concert pavilion, optional at waterpark/resort/amusement
    assert client.get("/api/venues/kaveri-arena/security-policy").json()["clear_bag_required"] is True
    assert client.get("/api/venues/neela-lagoon/security-policy").json()["clear_bag_required"] is False

    # Arena Buddy uses shared policy data via fallback without inventing rules
    class _DownProvider:
        async def generate_turn(self, **_kwargs):
            return GeminiTurnResult(ok=False, error_code="quota_exhausted", error_message="Quota")

    set_gemini_provider_for_tests(_DownProvider())
    vis_tok, _ = _login(client, "visitor.kaveri@arena360.demo")
    chat_res = client.post(
        "/api/buddy/chat",
        json={"venue_id": "kaveri-arena", "message": "What bag size is allowed inside?"},
        headers=_bearer(vis_tok),
    )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert body["provider_mode"] == "fallback"
    assert FALLBACK_PROVIDER_NOTICE in (body.get("provider_notice") or "")
    assert "30 cm" in body["assistant_message"]
    assert any(c["card_type"] == "security_policy" for c in body["cards"])

    stock_res = client.post(
        "/api/buddy/chat",
        json={"venue_id": "kaveri-arena", "message": "Check concession item availability"},
        headers=_bearer(vis_tok),
    )
    assert stock_res.status_code == 200
    assert any(c["card_type"] == "concession_stock" for c in stock_res.json()["cards"])


@pytest.mark.api
def test_parking_pin_crud_ownership_gps_manual_and_buddy_recall(client_m9):
    client, TestingSessionLocal, _redis, _mongo, _settings = client_m9
    vis_tok_1, _ = _login(client, "visitor.kaveri@arena360.demo")
    vis_tok_2, _ = _login(client, "visitor.deccan@arena360.demo")
    ven_tok, _ = _login(client, "vendor.v-st-1@arena360.demo")

    # Initially empty
    assert client.get("/api/venues/kaveri-arena/parking-pin", headers=_bearer(vis_tok_1)).json() is None

    # Save manual fallback pin (no GPS)
    parking_lots = client.get("/api/venues/kaveri-arena/parking").json()["parking_locations"]
    lot_id = parking_lots[0]["id"]
    save_manual = client.put(
        "/api/venues/kaveri-arena/parking-pin",
        json={
            "parking_location_id": lot_id,
            "area_label": parking_lots[0]["zone_name"],
            "floor_level": "Level 2",
            "zone_label": "West Bay",
            "slot_number": "C-44",
            "notes": "Near lift lobby",
            "location_source": "manual",
        },
        headers=_bearer(vis_tok_1),
    )
    assert save_manual.status_code == 200, save_manual.text
    pin = save_manual.json()
    assert pin["has_gps_coordinates"] is False
    assert pin["maps_url"] is None
    assert pin["is_reservation"] is False

    # Edit with GPS coordinates -> external Google Maps link generated
    save_gps = client.put(
        "/api/venues/kaveri-arena/parking-pin",
        json={
            "parking_location_id": lot_id,
            "area_label": parking_lots[0]["zone_name"],
            "floor_level": "Level 2",
            "zone_label": "West Bay",
            "slot_number": "C-45",
            "latitude": 12.971599,
            "longitude": 77.594566,
            "gps_accuracy_meters": 8.5,
            "location_source": "browser_gps",
        },
        headers=_bearer(vis_tok_1),
    )
    assert save_gps.status_code == 200
    assert save_gps.json()["has_gps_coordinates"] is True
    assert "12.971599,77.594566" in save_gps.json()["maps_url"]

    # Ownership isolation: another visitor and vendor CANNOT see vis_tok_1's private pin!
    assert client.get("/api/venues/kaveri-arena/parking-pin", headers=_bearer(vis_tok_2)).json() is None
    assert client.get("/api/venues/kaveri-arena/parking-pin", headers=_bearer(ven_tok)).json() is None

    # Cross-venue parking lot ID rejected
    bad_lot = client.put(
        "/api/venues/neela-lagoon/parking-pin",
        json={"parking_location_id": lot_id, "area_label": "Wrong venue lot", "location_source": "manual"},
        headers=_bearer(vis_tok_1),
    )
    assert bad_lot.status_code == 400

    # Arena Buddy fallback recalls visitor's own saved car pin safely
    class _DownProvider:
        async def generate_turn(self, **_kwargs):
            return GeminiTurnResult(ok=False, error_code="timeout", error_message="Timeout")

    set_gemini_provider_for_tests(_DownProvider())
    buddy_car = client.post(
        "/api/buddy/chat",
        json={"venue_id": "kaveri-arena", "message": "Where did I park my car?"},
        headers=_bearer(vis_tok_1),
    )
    assert buddy_car.status_code == 200
    assert "C-45" in buddy_car.json()["assistant_message"]
    assert any(c["card_type"] == "parking_pin" for c in buddy_car.json()["cards"])

    # Delete removes pin from DB
    del_res = client.delete("/api/venues/kaveri-arena/parking-pin", headers=_bearer(vis_tok_1))
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    with TestingSessionLocal() as db:
        assert db.scalar(select(ParkingPin).where(ParkingPin.venue_id == "kaveri-arena")) is None


@pytest.mark.api
def test_concession_stock_caching_invalidation_oversell_prevention_and_redis_fallback(client_m9):
    client, TestingSessionLocal, fake_redis, _mongo, _settings = client_m9
    vis_tok, vis_user = _login(client, "visitor.kaveri@arena360.demo")
    ven_tok, ven_user = _login(client, "vendor.v-st-1@arena360.demo")

    vendor_id = ven_user["vendor_id"]
    locs = client.get("/api/venues/kaveri-arena/delivery-locations").json()["delivery_locations"]

    # Fetch menu -> populates venue-and-vendor-scoped Redis cache
    menu1 = client.get(f"/api/vendors/{vendor_id}/menu")
    assert menu1.status_code == 200
    item = menu1.json()["items"][0]
    cache_key = redis_service.namespaced_key(
        redis_service.concession_menu_cache_key("kaveri-arena", vendor_id)
    )
    assert cache_key in fake_redis.store

    # Vendor updates stock_quantity to 3 -> invalidates cache & emits OutboxEvent menu.availability_changed
    upd = client.patch(
        f"/api/vendors/{vendor_id}/menu/{item['id']}",
        json={"stock_quantity": 3},
        headers=_bearer(ven_tok),
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["stock_quantity"] == 3
    assert cache_key not in fake_redis.store

    # Re-read menu -> sees stock=3
    assert client.get(f"/api/vendors/{vendor_id}/menu").json()["items"][0]["stock_quantity"] == 3

    # Corrupt / stale cache must NEVER override authoritative DB stock at checkout!
    fake_redis.store[cache_key] = '{"items":[{"stock_quantity":999}]}'

    # Concurrent checkouts for qty=2 when stock_quantity=3 -> ONLY ONE succeeds, second gets 409!
    def attempt_checkout(idx: int):
        return client.post(
            "/api/checkouts",
            json={
                "venue_id": "kaveri-arena",
                "user_id": vis_user["id"],
                "delivery_location_id": locs[0]["id"],
                "delivery_mode": "immediate",
                "items": [{"menu_item_id": item["id"], "quantity": 2}],
                "idempotency_key": f"m9-stock-race-{idx}",
            },
            headers=_bearer(vis_tok),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_checkout, [1, 2]))

    codes = sorted(r.status_code for r in results)
    assert codes == [201, 409], f"Expected [201, 409], got {codes}"

    # Verify DB stock is 1 (never negative!) and cache was invalidated
    with TestingSessionLocal() as db:
        assert db.get(MenuItem, item["id"]).stock_quantity == 1
        assert db.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == "menu.availability_changed")
        ) is not None

    # Cancelling the committed order restores stock back to 3 and clears cache
    created_order_id = next(r for r in results if r.status_code == 201).json()["orders"][0]["id"]
    cancel = client.post(f"/api/orders/{created_order_id}/cancel", headers=_bearer(vis_tok))
    assert cancel.status_code == 200
    with TestingSessionLocal() as db:
        assert db.get(MenuItem, item["id"]).stock_quantity == 3

    # Redis outage -> graceful PostgreSQL fallback still works cleanly!
    fake_redis.fail = True
    fallback_menu = client.get(f"/api/vendors/{vendor_id}/menu")
    assert fallback_menu.status_code == 200
    assert fallback_menu.json()["items"][0]["stock_quantity"] == 3


@pytest.mark.api
def test_ticket_anti_abuse_rate_limit_expired_renewal_and_admin_throughput(client_m9):
    client, TestingSessionLocal, _redis, fake_mongo, _settings = client_m9
    vis_tok, vis_user = _login(client, "visitor.kaveri@arena360.demo")
    stf_tok, _ = _login(client, "staff.kaveri@arena360.demo")
    adm_tok, _ = _login(client, "admin.kaveri@arena360.demo")
    other_adm_tok, _ = _login(client, "admin.aravalli@arena360.demo")

    # 1. Duplicate active demo-pass prevention: requesting demo pass at neela-lagoon twice creates only 1 pass
    p1 = client.post("/api/tickets/demo-pass", json={"venue_id": "neela-lagoon"}, headers=_bearer(vis_tok))
    assert p1.status_code == 201
    p2 = client.post("/api/tickets/demo-pass", json={"venue_id": "neela-lagoon"}, headers=_bearer(vis_tok))
    assert p2.status_code == 200
    assert p2.json()["id"] == p1.json()["id"]

    # 2. Expired pass renewal STILL works cleanly!
    with TestingSessionLocal() as db:
        t = db.get(Ticket, p1.json()["id"])
        t.valid_until = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    renewed = client.post("/api/tickets/demo-pass", json={"venue_id": "neela-lagoon"}, headers=_bearer(vis_tok))
    assert renewed.status_code == 201
    assert renewed.json()["id"] != p1.json()["id"]

    # 3. Issuance rate limit triggers 429 + Retry-After + suspicious audit event in MongoDB
    r4 = client.post("/api/tickets/demo-pass", json={"venue_id": "aravalli-park"}, headers=_bearer(vis_tok))
    assert r4.status_code == 201
    r5 = client.post("/api/tickets/demo-pass", json={"venue_id": "bayview-resort"}, headers=_bearer(vis_tok))
    assert r5.status_code == 429
    assert int(r5.headers["Retry-After"]) >= 1
    assert any(
        d["event_type"] == "ticket.issuance_rate_limited"
        for d in fake_mongo["operational_events"].docs
    )

    # 4. Gate-Scan Throughput Monitoring: valid, duplicate, expired, wrong-gate metrics
    qr_tok = client.get("/api/tickets/tkt-90421/qr", headers=_bearer(vis_tok)).json()["qr_token"]
    assert client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-a", "ticket_ref_or_token": qr_tok},
        headers=_bearer(stf_tok),
    ).json()["outcome"] == "wrong_gate"

    assert client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": qr_tok},
        headers=_bearer(stf_tok),
    ).json()["valid"] is True

    assert client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": "A360-KVA-108-22"},
        headers=_bearer(stf_tok),
    ).json()["outcome"] == "already_used"

    # Admin throughput check & cross-venue / non-admin RBAC
    assert client.get(
        "/api/admin/venues/kaveri-arena/ticket-throughput",
        headers=_bearer(vis_tok),
    ).status_code == 403
    assert client.get(
        "/api/admin/venues/kaveri-arena/ticket-throughput",
        headers=_bearer(other_adm_tok),
    ).status_code == 403

    tp = client.get(
        "/api/admin/venues/kaveri-arena/ticket-throughput",
        headers=_bearer(adm_tok),
    )
    assert tp.status_code == 200
    tp_body = tp.json()
    assert tp_body["is_simulated_telemetry"] is False
    assert tp_body["total_attempts"] >= 3
    assert tp_body["successful_admissions"] >= 1
    assert tp_body["duplicate_attempts"] >= 1
    assert tp_body["wrong_gate_rejections"] >= 1
    assert tp_body["peak_admissions_per_minute"] >= 1
    assert len(tp_body["per_gate_breakdown"]) >= 1
