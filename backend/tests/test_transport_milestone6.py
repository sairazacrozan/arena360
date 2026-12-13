"""Milestone 6 tests: Shuttle Reservations, Smart Parking, GateFlow Integration, and RBAC."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models import ParkingLocation, Shuttle, Ticket

DEMO_PW = "TestDemoPass!123"


def _make_client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def _login_headers(client: TestClient, email: str, password: str = DEMO_PW) -> tuple[dict[str, str], dict]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


@pytest.mark.parametrize(
    "venue_id",
    ["kaveri-arena", "neela-lagoon", "aravalli-park", "bayview-resort", "deccan-pavilion"],
)
def test_all_five_venues_shuttles_parking_and_recommendations(seeded_session_factory, venue_id):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        sh_resp = client.get(f"/api/venues/{venue_id}/shuttles")
        assert sh_resp.status_code == 200, sh_resp.text
        shuttles = sh_resp.json()["shuttles"]
        assert len(shuttles) >= 2

        pk_resp = client.get(f"/api/venues/{venue_id}/parking")
        assert pk_resp.status_code == 200, pk_resp.text
        pk_body = pk_resp.json()
        assert len(pk_body["parking_locations"]) >= 2
        for lot in pk_body["parking_locations"]:
            assert lot["available_spaces"] == lot["total_spaces"] - lot["occupied_spaces"]
            assert lot["is_reservable"] is False

        rec_resp = client.get(f"/api/venues/{venue_id}/transport-recommendations")
        assert rec_resp.status_code == 200, rec_resp.text
        rec = rec_resp.json()
        assert rec["gate_id"] is not None
        assert rec["recommended_shuttle"] is not None
        assert rec["recommended_parking"] is not None
        assert rec["is_parking_reservable"] is False
    finally:
        app.dependency_overrides.clear()


def test_shuttle_reservation_idempotency_cancellation_and_capacity_restoration(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        vis_headers, _ = _login_headers(client, "visitor.kaveri@arena360.demo")

        before_sh = client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
        sh1_before = next(s for s in before_sh if s["id"] == "st-sh-1")
        initial_seats = sh1_before["seats_remaining"]

        payload = {
            "venue_id": "kaveri-arena",
            "shuttle_id": "st-sh-1",
            "seats_reserved": 2,
            "requires_accessible": True,
            "notes": "Wheelchair priority",
        }
        create_1 = client.post(
            "/api/shuttle-reservations",
            json=payload,
            headers={**vis_headers, "Idempotency-Key": "idem-sh-001"},
        )
        assert create_1.status_code == 201, create_1.text
        res_data = create_1.json()
        assert res_data["status"] == "Reserved"
        assert res_data["seats_reserved"] == 2
        assert res_data["reservation_reference"].startswith("SH-KAV-")

        # Duplicate submission with identical Idempotency-Key returns 200 without deducting again
        create_dup = client.post(
            "/api/shuttle-reservations",
            json=payload,
            headers={**vis_headers, "Idempotency-Key": "idem-sh-001"},
        )
        assert create_dup.status_code == 200
        assert create_dup.json()["id"] == res_data["id"]

        after_reserve = client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
        sh1_after = next(s for s in after_reserve if s["id"] == "st-sh-1")
        assert sh1_after["seats_remaining"] == initial_seats - 2

        # List & get reservation
        list_resp = client.get("/api/shuttle-reservations?venue_id=kaveri-arena", headers=vis_headers)
        assert list_resp.status_code == 200
        assert any(r["id"] == res_data["id"] for r in list_resp.json())

        get_resp = client.get(f"/api/shuttle-reservations/{res_data['id']}", headers=vis_headers)
        assert get_resp.status_code == 200

        # Cancel reservation -> restores seats_remaining
        cancel_resp = client.post(
            f"/api/shuttle-reservations/{res_data['id']}/cancel",
            headers=vis_headers,
        )
        assert cancel_resp.status_code == 200, cancel_resp.text
        assert cancel_resp.json()["status"] == "Cancelled"
        assert cancel_resp.json()["can_cancel"] is False

        # Double cancel rejected
        cancel_again = client.post(
            f"/api/shuttle-reservations/{res_data['id']}/cancel",
            headers=vis_headers,
        )
        assert cancel_again.status_code == 400

        after_cancel = client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
        sh1_restored = next(s for s in after_cancel if s["id"] == "st-sh-1")
        assert sh1_restored["seats_remaining"] == initial_seats
    finally:
        app.dependency_overrides.clear()


def test_capacity_validation_departed_rejection_and_concurrent_overbooking(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        vis_headers, _ = _login_headers(client, "visitor.kaveri@arena360.demo")
        adm_headers, _ = _login_headers(client, "admin.kaveri@arena360.demo")

        # Full shuttle st-sh-3 (0 seats remaining) rejected
        full_resp = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "kaveri-arena", "shuttle_id": "st-sh-3", "seats_reserved": 1},
            headers=vis_headers,
        )
        assert full_resp.status_code == 409

        # Admin sets st-sh-2 to only 2 remaining seats, then two concurrent requests ask for 2 seats each
        patch_resp = client.patch(
            "/api/admin/shuttles/st-sh-2",
            json={"seats_remaining": 2},
            headers=adm_headers,
        )
        assert patch_resp.status_code == 200

        def attempt_book(key: str):
            return client.post(
                "/api/shuttle-reservations",
                json={"venue_id": "kaveri-arena", "shuttle_id": "st-sh-2", "seats_reserved": 2},
                headers={**vis_headers, "Idempotency-Key": key},
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            r1, r2 = list(pool.map(attempt_book, ["conc-1", "conc-2"]))

        codes = sorted([r1.status_code, r2.status_code])
        assert codes == [201, 409], f"Expected [201, 409], got {codes}: {r1.text} / {r2.text}"

        # Mark shuttle departed -> reject reservation and reject cancel
        dep_resp = client.patch(
            "/api/admin/shuttles/st-sh-2",
            json={"status": "Departed"},
            headers=adm_headers,
        )
        assert dep_resp.status_code == 200

        past_reserve = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "kaveri-arena", "shuttle_id": "st-sh-2", "seats_reserved": 1},
            headers=vis_headers,
        )
        assert past_reserve.status_code == 409

        booked_res = r1.json() if r1.status_code == 201 else r2.json()
        cancel_departed = client.post(
            f"/api/shuttle-reservations/{booked_res['id']}/cancel",
            headers=vis_headers,
        )
        assert cancel_departed.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_cross_venue_ownership_and_admin_rbac(seeded_session_factory, monkeypatch):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        kaveri_vis, _ = _login_headers(client, "visitor.kaveri@arena360.demo")
        neela_vis, _ = _login_headers(client, "visitor.neela@arena360.demo")
        kaveri_adm, _ = _login_headers(client, "admin.kaveri@arena360.demo")
        neela_adm, _ = _login_headers(client, "admin.neela@arena360.demo")

        # Cross-venue reservation rejected (neela visitor at kaveri shuttle)
        cross_res = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "kaveri-arena", "shuttle_id": "st-sh-1", "seats_reserved": 1},
            headers=neela_vis,
        )
        assert cross_res.status_code == 403

        # Kaveri visitor reserves cleanly, then neela visitor cannot read or cancel it
        created = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "kaveri-arena", "shuttle_id": "st-sh-1", "seats_reserved": 1},
            headers=kaveri_vis,
        )
        assert created.status_code == 201
        res_id = created.json()["id"]

        assert client.get(f"/api/shuttle-reservations/{res_id}", headers=neela_vis).status_code == 403
        assert client.post(f"/api/shuttle-reservations/{res_id}/cancel", headers=neela_vis).status_code == 403

        # Non-admin cannot access admin endpoints
        assert client.patch("/api/admin/shuttles/st-sh-1", json={"status": "Unavailable"}, headers=kaveri_vis).status_code == 403
        assert client.patch("/api/admin/parking/st-pk-c", json={"occupied_spaces": 260}, headers=kaveri_vis).status_code == 403
        assert client.get("/api/admin/venues/kaveri-arena/transport", headers=kaveri_vis).status_code == 403

        # Cross-venue admin rejected
        assert client.patch("/api/admin/shuttles/st-sh-1", json={"status": "Unavailable"}, headers=neela_adm).status_code == 403
        assert client.patch("/api/admin/parking/st-pk-c", json={"occupied_spaces": 260}, headers=neela_adm).status_code == 403
        assert client.get("/api/admin/venues/kaveri-arena/transport", headers=neela_adm).status_code == 403

        # Valid same-venue admin updates parking & shuttle
        pk_patch = client.patch(
            "/api/admin/parking/st-pk-c",
            json={"occupied_spaces": 310},
            headers=kaveri_adm,
        )
        assert pk_patch.status_code == 200, pk_patch.text
        pk_body = pk_patch.json()
        assert pk_body["available_spaces"] == pk_body["total_spaces"] - 310
        assert pk_body["operating_status"] == "Filling Fast"

        # Invalid parking bounds rejected (400 exceeds total_spaces 320)
        bad_pk = client.patch(
            "/api/admin/parking/st-pk-c",
            json={"occupied_spaces": 400},
            headers=kaveri_adm,
        )
        assert bad_pk.status_code == 400

        # Demo parking simulation blocked when ENABLE_DEMO_MUTATIONS=false
        monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "false")
        get_settings.cache_clear()
        disabled_pk = client.patch(
            "/api/admin/parking/st-pk-c",
            json={"occupied_spaces": 120},
            headers=kaveri_adm,
        )
        assert disabled_pk.status_code == 403
    finally:
        monkeypatch.delenv("ENABLE_DEMO_MUTATIONS", raising=False)
        get_settings.cache_clear()
        app.dependency_overrides.clear()


def test_accessible_transport_gateflow_and_e2e_workflow(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        vis_headers, _ = _login_headers(client, "visitor.kaveri@arena360.demo")

        # Mark visitor's ticket as requiring accessible step-free access
        with TestingSessionLocal() as db:
            ticket = db.get(Ticket, "tkt-90421")
            assert ticket is not None
            ticket.requires_accessible = True
            # Also make parking st-pk-c stale and verify recommendation avoids or flags it safely
            lot_c = db.get(ParkingLocation, "st-pk-c")
            lot_c.updated_at = datetime.now(timezone.utc) - timedelta(hours=4)
            db.commit()

        # 1. Visitor receives GateFlow recommendation (Gate C)
        gf_rec = client.post(
            "/api/venues/kaveri-arena/gate-recommendations",
            json={"ticket_id": "tkt-90421", "reserve_allocation": False},
            headers=vis_headers,
        )
        assert gf_rec.status_code == 200
        assert gf_rec.json()["recommended_gate"]["gate"]["id"] == "gate-c"

        # 2. Transport recommendations match Gate C + accessibility (prefers st-sh-1 & st-pk-ne)
        t_rec = client.get(
            "/api/venues/kaveri-arena/transport-recommendations?ticket_id=tkt-90421",
            headers=vis_headers,
        )
        assert t_rec.status_code == 200, t_rec.text
        rec_body = t_rec.json()
        assert rec_body["require_accessible"] is True
        assert rec_body["gate_id"] == "gate-c"
        assert rec_body["recommended_shuttle"]["shuttle"]["id"] == "st-sh-1"
        assert rec_body["recommended_shuttle"]["shuttle"]["is_accessible"] is True
        assert "currently full" in rec_body["shuttle_guidance"].lower()
        assert rec_body["recommended_parking"]["parking"]["id"] == "st-pk-ne"

        # 3. Visitor reserves recommended shuttle -> views confirmation -> cancels -> seats restored
        seats_before = rec_body["recommended_shuttle"]["shuttle"]["seats_remaining"]
        booked = client.post(
            "/api/shuttle-reservations",
            json={
                "venue_id": "kaveri-arena",
                "shuttle_id": "st-sh-1",
                "seats_reserved": 3,
                "requires_accessible": True,
            },
            headers=vis_headers,
        )
        assert booked.status_code == 201
        res_id = booked.json()["id"]

        after_book = client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
        assert next(s for s in after_book if s["id"] == "st-sh-1")["seats_remaining"] == seats_before - 3

        cancelled = client.post(f"/api/shuttle-reservations/{res_id}/cancel", headers=vis_headers)
        assert cancelled.status_code == 200
        after_cancel = client.get("/api/venues/kaveri-arena/shuttles").json()["shuttles"]
        assert next(s for s in after_cancel if s["id"] == "st-sh-1")["seats_remaining"] == seats_before
    finally:
        app.dependency_overrides.clear()


def test_single_visitor_multi_venue_demo_pass_shuttle_seatserve_and_gateflow(seeded_session_factory, monkeypatch):
    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        vis_headers, vis_user = _login_headers(client, "visitor.kaveri@arena360.demo")
        adm_headers, _ = _login_headers(client, "admin.kaveri@arena360.demo")

        # 1. Before pass at Deccan Live Pavilion: shuttle & checkout prompt friendly 403, GateFlow still works
        pre_rec = client.get("/api/venues/deccan-pavilion/transport-recommendations", headers=vis_headers)
        assert pre_rec.status_code == 200
        assert pre_rec.json()["has_eligible_pass"] is False

        pre_sh = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "deccan-pavilion", "shuttle_id": "ev-sh-1", "seats_reserved": 2},
            headers=vis_headers,
        )
        assert pre_sh.status_code == 403
        assert "get a venue pass" in pre_sh.json()["detail"].lower()

        pre_food = client.post(
            "/api/checkouts",
            json={
                "venue_id": "deccan-pavilion",
                "user_id": vis_user["id"],
                "delivery_location_id": "loc-ev-1",
                "delivery_mode": "immediate",
                "items": [{"menu_item_id": "ev-food-1", "quantity": 1}],
            },
            headers=vis_headers,
        )
        assert pre_food.status_code == 403
        assert "get a venue pass" in pre_food.json()["detail"].lower()

        pre_gf = client.post(
            "/api/venues/deccan-pavilion/gate-recommendations",
            json={"user_id": vis_user["id"], "reserve_allocation": False},
            headers=vis_headers,
        )
        assert pre_gf.status_code == 200
        assert pre_gf.json()["ticket_id"] is None

        # Non-visitor and disabled demo mode cannot issue demo passes
        assert client.post("/api/tickets/demo-pass", json={"venue_id": "deccan-pavilion"}, headers=adm_headers).status_code == 403
        monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "false")
        get_settings.cache_clear()
        assert client.post("/api/tickets/demo-pass", json={"venue_id": "deccan-pavilion"}, headers=vis_headers).status_code == 403
        monkeypatch.delenv("ENABLE_DEMO_MUTATIONS", raising=False)
        get_settings.cache_clear()

        # 2. Obtain demo pass for all remaining venues and verify idempotency + services
        for venue_id, shuttle_id, loc_id, item_id in [
            ("deccan-pavilion", "ev-sh-1", "loc-ev-1", "ev-food-1"),
            ("neela-lagoon", "wp-sh-1", "loc-wp-1", "wp-food-1"),
            ("aravalli-park", "ap-sh-1", "loc-ap-1", "ap-food-1"),
            ("bayview-resort", "rs-sh-1", "loc-rs-1", "rs-food-1"),
        ]:
            pass_1 = client.post(
                "/api/tickets/demo-pass",
                json={"venue_id": venue_id},
                headers=vis_headers,
            )
            assert pass_1.status_code == 201, pass_1.text
            p_body = pass_1.json()
            assert p_body["venue_id"] == venue_id
            assert p_body["is_demo"] is True
            assert "Demo" in p_body["tier"]

            # Idempotent repeat call returns 200 with same pass
            pass_2 = client.post(
                "/api/tickets/demo-pass",
                json={"venue_id": venue_id},
                headers=vis_headers,
            )
            assert pass_2.status_code == 200
            assert pass_2.json()["id"] == p_body["id"]

            # GateFlow now binds to the newly issued pass for this venue
            gf_after = client.post(
                f"/api/venues/{venue_id}/gate-recommendations",
                json={"user_id": vis_user["id"], "reserve_allocation": False},
                headers=vis_headers,
            )
            assert gf_after.status_code == 200
            assert gf_after.json()["ticket_id"] == p_body["id"]

            # Transport recommendation confirms pass eligibility & reserves/cancels shuttle
            t_rec = client.get(f"/api/venues/{venue_id}/transport-recommendations", headers=vis_headers)
            assert t_rec.status_code == 200
            assert t_rec.json()["has_eligible_pass"] is True

            res_ok = client.post(
                "/api/shuttle-reservations",
                json={"venue_id": venue_id, "shuttle_id": shuttle_id, "seats_reserved": 2},
                headers=vis_headers,
            )
            assert res_ok.status_code == 201, res_ok.text
            cancel_ok = client.post(
                f"/api/shuttle-reservations/{res_ok.json()['id']}/cancel",
                headers=vis_headers,
            )
            assert cancel_ok.status_code == 200

            # SeatServe checkout also works at explored venue
            food_ok = client.post(
                "/api/checkouts",
                json={
                    "venue_id": venue_id,
                    "user_id": vis_user["id"],
                    "delivery_location_id": loc_id,
                    "delivery_mode": "immediate",
                    "items": [{"menu_item_id": item_id, "quantity": 1}],
                },
                headers=vis_headers,
            )
            assert food_ok.status_code == 201, food_ok.text

        # All 5 venues now present in GET /api/tickets for single visitor
        all_passes = client.get("/api/tickets", headers=vis_headers).json()
        assert {p["venue_id"] for p in all_passes} == {
            "kaveri-arena",
            "deccan-pavilion",
            "neela-lagoon",
            "aravalli-park",
            "bayview-resort",
        }
    finally:
        monkeypatch.delenv("ENABLE_DEMO_MUTATIONS", raising=False)
        get_settings.cache_clear()
        app.dependency_overrides.clear()


def test_general_ticket_eligibility_expired_pass_blocking_and_buddy_consistency(
    seeded_session_factory, monkeypatch
):
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select
    from app.config import get_settings
    from app.models import Ticket
    from app.services import mongo_service, redis_service
    from app.services.gemini_provider import GeminiFunctionCall, GeminiTurnResult, set_gemini_provider_for_tests
    from tests.test_buddy_milestone8 import ExtendedFakeMongoDb, ScriptedGeminiProvider
    from tests.test_realtime_milestone7 import FakeAsyncRedis

    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "true")
    get_settings.cache_clear()
    fake_redis = FakeAsyncRedis()
    fake_mongo = ExtendedFakeMongoDb()
    redis_service.set_redis_client_for_tests(fake_redis)
    mongo_service.set_mongo_db_for_tests(fake_mongo)

    TestingSessionLocal, _ = seeded_session_factory
    client = _make_client(TestingSessionLocal)
    try:
        # 1. Register a brand-new Aravalli Adventure Park visitor -> receives starter General Access ticket
        reg_resp = client.post(
            "/api/auth/register",
            json={
                "email": "aravalli.general@example.com",
                "password": "StrongPass!123",
                "display_name": "Aravalli Guest",
                "venue_id": "aravalli-park",
                "requires_accessible": False,
            },
        )
        assert reg_resp.status_code == 201, reg_resp.text
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        passes = client.get("/api/tickets?venue_id=aravalli-park", headers=headers).json()
        assert len(passes) == 1
        general_pass = passes[0]
        assert "General" in general_pass["valid_zone"]
        assert general_pass["is_currently_valid"] is True
        assert general_pass["validity_status"] == "valid"

        # Transport recommendations must reflect eligibility for General pass holders
        rec = client.get(
            f"/api/venues/aravalli-park/transport-recommendations?ticket_id={general_pass['id']}",
            headers=headers,
        ).json()
        assert rec["has_eligible_pass"] is True
        assert rec["eligibility_message"] is None

        # Reserve 1 seat on Hinjawadi Weekend Shuttle (ap-sh-2) -> succeeds
        shuttles_before = client.get("/api/venues/aravalli-park/shuttles").json()["shuttles"]
        hinjawadi = next(s for s in shuttles_before if s["id"] == "ap-sh-2")
        assert hinjawadi["route_name"] == "Hinjawadi Weekend Shuttle"

        book = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "aravalli-park", "shuttle_id": "ap-sh-2", "seats_reserved": 1},
            headers=headers,
        )
        assert book.status_code == 201, book.text
        res_id = book.json()["id"]

        shuttles_after = client.get("/api/venues/aravalli-park/shuttles").json()["shuttles"]
        assert next(s for s in shuttles_after if s["id"] == "ap-sh-2")["seats_remaining"] == (
            hinjawadi["seats_remaining"] - 1
        )

        # Cancel restores capacity
        cancel = client.post(f"/api/shuttle-reservations/{res_id}/cancel", headers=headers)
        assert cancel.status_code == 200
        shuttles_restored = client.get("/api/venues/aravalli-park/shuttles").json()["shuttles"]
        assert next(s for s in shuttles_restored if s["id"] == "ap-sh-2")["seats_remaining"] == hinjawadi["seats_remaining"]

        # 2. Arena Buddy check_venue_access + two-step shuttle reservation work with General pass too
        set_gemini_provider_for_tests(
            ScriptedGeminiProvider(
                turns=[
                    GeminiTurnResult(
                        ok=True,
                        function_calls=[
                            GeminiFunctionCall("check_venue_access", {}),
                            GeminiFunctionCall("prepare_shuttle_reservation", {"shuttle_id": "ap-sh-2", "seats_reserved": 1}),
                        ],
                    ),
                    GeminiTurnResult(ok=True, text="Shuttle reservation preview ready for Hinjawadi Weekend Shuttle."),
                ]
            )
        )
        buddy_chat = client.post(
            "/api/buddy/chat",
            json={"venue_id": "aravalli-park", "message": "Reserve 1 seat on Hinjawadi Weekend Shuttle"},
            headers=headers,
        )
        assert buddy_chat.status_code == 200, buddy_chat.text
        action_id = buddy_chat.json()["pending_action"]["action_id"]
        buddy_conf = client.post(f"/api/buddy/actions/{action_id}/confirm", headers=headers)
        assert buddy_conf.status_code == 200, buddy_conf.text
        assert buddy_conf.json()["transaction_reference"].startswith("SH-")

        # 3. Expire the General ticket -> both Shuttle & Parking and Arena Buddy must block reservation cleanly
        with TestingSessionLocal() as db:
            t = db.scalar(select(Ticket).where(Ticket.id == general_pass["id"]))
            t.valid_until = datetime.now(timezone.utc) - timedelta(minutes=15)
            db.commit()

        expired_passes = client.get("/api/tickets?venue_id=aravalli-park", headers=headers).json()
        assert expired_passes[0]["is_currently_valid"] is False
        assert expired_passes[0]["validity_status"] == "expired"

        expired_rec = client.get("/api/venues/aravalli-park/transport-recommendations", headers=headers).json()
        assert expired_rec["has_eligible_pass"] is False
        assert "expired" in (expired_rec["eligibility_message"] or "").lower()

        blocked_book = client.post(
            "/api/shuttle-reservations",
            json={"venue_id": "aravalli-park", "shuttle_id": "ap-sh-2", "seats_reserved": 1},
            headers=headers,
        )
        assert blocked_book.status_code == 403
        assert "expired" in blocked_book.json()["detail"].lower()

        # Getting a fresh demo pass after expiration restores eligibility immediately without failing
        reissued = client.post("/api/tickets/demo-pass", json={"venue_id": "aravalli-park"}, headers=headers)
        assert reissued.status_code == 201
        assert reissued.json()["is_currently_valid"] is True
        restored_rec = client.get("/api/venues/aravalli-park/transport-recommendations", headers=headers).json()
        assert restored_rec["has_eligible_pass"] is True
    finally:
        monkeypatch.delenv("ENABLE_DEMO_MUTATIONS", raising=False)
        get_settings.cache_clear()
        app.dependency_overrides.clear()

