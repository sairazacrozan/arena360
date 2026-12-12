from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest

from app.database import get_db
from app.main import app
from app.models import EntranceGate, Ticket, User
from app.security import create_access_token
from app.services import auth_service


@pytest.fixture()
def client_with_db(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    auth_service.reset_login_rate_limiter()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    auth_service.reset_login_rate_limiter()


def _login(client: TestClient, email: str, password: str = "TestDemoPass!123") -> tuple[str, dict]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    body = res.json()
    assert "password_hash" not in str(body)
    return body["access_token"], body


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.api
def test_registration_login_rate_limit_refresh_logout_and_expired_token(client_with_db):
    client, TestingSessionLocal = client_with_db

    # Public registration rejects privileged roles
    r_priv = client.post(
        "/api/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "StrongPassword!123",
            "display_name": "Attacker",
            "venue_id": "kaveri-arena",
            "role": "admin",
        },
    )
    assert r_priv.status_code == 403

    # Valid visitor registration
    r_reg = client.post(
        "/api/auth/register",
        json={
            "email": "new.visitor@example.com",
            "password": "StrongPassword!123",
            "display_name": "Neha Sharma",
            "venue_id": "kaveri-arena",
            "requires_accessible": True,
        },
    )
    assert r_reg.status_code == 201
    reg_data = r_reg.json()
    assert reg_data["user"]["role"] == "visitor"
    assert "password_hash" not in reg_data["user"]
    access = reg_data["access_token"]
    csrf = reg_data["csrf_token"]

    # /api/auth/me works with Bearer token and never returns password hash
    r_me = client.get("/api/auth/me", headers=_bearer(access))
    assert r_me.status_code == 200
    assert r_me.json()["email"] == "new.visitor@example.com"

    # Refresh requires matching CSRF header + HttpOnly cookie
    r_refresh_bad_csrf = client.post("/api/auth/refresh", headers={"X-CSRF-Token": "wrong"})
    assert r_refresh_bad_csrf.status_code == 403

    r_refresh_ok = client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r_refresh_ok.status_code == 200
    new_csrf = r_refresh_ok.json()["csrf_token"]

    # Logout revokes refresh session
    r_logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": new_csrf})
    assert r_logout.status_code == 200
    r_refresh_after = client.post("/api/auth/refresh", headers={"X-CSRF-Token": new_csrf})
    assert r_refresh_after.status_code == 401

    # Invalid password & abuse lockout (5 failures -> 429)
    for _ in range(5):
        r_bad = client.post(
            "/api/auth/login",
            json={"email": "new.visitor@example.com", "password": "WrongPassword!"},
        )
        assert r_bad.status_code == 401

    r_locked = client.post(
        "/api/auth/login",
        json={"email": "new.visitor@example.com", "password": "StrongPassword!123"},
    )
    assert r_locked.status_code == 429

    # Expired JWT token rejected with 401
    with TestingSessionLocal() as db:
        u = db.get(User, reg_data["user"]["id"])
        expired_jwt, _ = create_access_token(u, expires_delta=timedelta(seconds=-10))
    r_exp = client.get("/api/auth/me", headers=_bearer(expired_jwt))
    assert r_exp.status_code == 401


@pytest.mark.api
def test_demo_header_bypass_rejected_and_rbac_cross_account_cross_venue(client_with_db):
    client, _ = client_with_db

    # Spoofed demo headers WITHOUT Bearer JWT must be rejected on protected endpoints
    spoof_admin = {"X-Demo-Role": "admin", "X-Demo-Actor-Id": "adm-kaveri-1"}
    spoof_visitor = {"X-Demo-Role": "visitor", "X-Demo-Actor-Id": "usr-kva-1"}
    assert client.get("/api/tickets", headers=spoof_visitor).status_code == 401
    assert client.get("/api/orders", headers=spoof_visitor).status_code == 401
    assert client.patch("/api/admin/gates/gate-c", json={"open_counters": 3}, headers=spoof_admin).status_code == 401
    assert (
        client.post(
            "/api/tickets/validate",
            json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": "A360-KVA-108-22"},
            headers=spoof_admin,
        ).status_code
        == 401
    )

    # Real logins for Kaveri visitor, Neela visitor, Kaveri vendor, and Kaveri staff
    kva_vis_tok, _ = _login(client, "visitor.kaveri@arena360.demo")
    nl_vis_tok, _ = _login(client, "visitor.neela@arena360.demo")
    kva_ven_tok, _ = _login(client, "vendor.v-st-1@arena360.demo")
    kva_stf_tok, _ = _login(client, "staff.kaveri@arena360.demo")

    # Cross-account order & ticket isolation
    assert client.get("/api/orders?user_id=usr-kva-1", headers=_bearer(nl_vis_tok)).status_code == 403
    assert client.get("/api/tickets/tkt-90421", headers=_bearer(nl_vis_tok)).status_code == 403
    assert client.get("/api/tickets/tkt-90421/qr", headers=_bearer(nl_vis_tok)).status_code == 403

    # Visitor cannot select another visitor's ticket in GateFlow
    r_steal_tkt = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"ticket_id": "tkt-90421", "reserve_allocation": False},
        headers=_bearer(nl_vis_tok),
    )
    assert r_steal_tkt.status_code == 403

    # Vendor cannot validate tickets or access other vendor's orders
    assert client.get("/api/vendors/v-st-2/orders", headers=_bearer(kva_ven_tok)).status_code == 403
    assert (
        client.post(
            "/api/tickets/validate",
            json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": "A360-KVA-108-22"},
            headers=_bearer(kva_ven_tok),
        ).status_code
        == 403
    )

    # Cross-venue gate staff validation rejected with 403
    assert (
        client.post(
            "/api/tickets/validate",
            json={"venue_id": "neela-lagoon", "gate_id": "wp-gate-cabana", "ticket_ref_or_token": "A360-NEELA-CAB14"},
            headers=_bearer(kva_stf_tok),
        ).status_code
        == 403
    )

    # GateFlow automatically uses logged-in visitor's own ticket eligibility (gate-a is ineligible for tkt-90421)
    r_rec = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"reserve_allocation": False},
        headers=_bearer(kva_vis_tok),
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["ticket_id"] == "tkt-90421"


@pytest.mark.api
def test_qr_token_ticket_validation_failures_and_concurrency(client_with_db):
    client, TestingSessionLocal = client_with_db
    vis_tok, _ = _login(client, "visitor.kaveri@arena360.demo")
    stf_tok, _ = _login(client, "staff.kaveri@arena360.demo")

    # Fetch QR SVG & verify opaque token without leaking user email or credentials
    r_qr = client.get("/api/tickets/tkt-90421/qr", headers=_bearer(vis_tok))
    assert r_qr.status_code == 200
    qr_body = r_qr.json()
    assert qr_body["qr_token"]
    assert "<svg" in qr_body["svg_markup"]
    assert "visitor.kaveri@arena360.demo" not in qr_body["svg_markup"]

    # Wrong gate rejection (gate-a is ineligible for tkt-90421)
    r_wrong_gate = client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-a", "ticket_ref_or_token": qr_body["qr_token"]},
        headers=_bearer(stf_tok),
    )
    assert r_wrong_gate.status_code == 200
    assert r_wrong_gate.json()["valid"] is False
    assert r_wrong_gate.json()["message"] == "Please use an entrance permitted by your pass."

    # Wrong venue ticket does not leak holder info
    r_wrong_venue = client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": "A360-NEELA-CAB14"},
        headers=_bearer(stf_tok),
    )
    assert r_wrong_venue.status_code == 200
    assert r_wrong_venue.json()["valid"] is False
    assert r_wrong_venue.json()["holder_label"] is None
    assert r_wrong_venue.json()["message"] == "This pass is no longer valid."

    # Concurrent validation attempts: ONLY ONE can admit the pass; others receive already_used
    def validate_once():
        return client.post(
            "/api/tickets/validate",
            json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": qr_body["qr_token"]},
            headers=_bearer(stf_tok),
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: validate_once(), range(3)))

    valid_results = [r.json() for r in results if r.json()["valid"] is True]
    used_results = [r.json() for r in results if r.json()["outcome"] == "already_used"]
    assert len(valid_results) == 1
    assert valid_results[0]["message"] == "You're all set. Enjoy your visit!"
    assert len(used_results) == 2
    assert all(u["message"] == "This pass has already been used." for u in used_results)

    # Expired pass rejection
    with TestingSessionLocal() as db:
        t = db.get(Ticket, "tkt-90421")
        t.entry_status = "unused"
        t.valid_until = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    r_expired = client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": "gate-c", "ticket_ref_or_token": "A360-KVA-108-22"},
        headers=_bearer(stf_tok),
    )
    assert r_expired.json()["valid"] is False
    assert r_expired.json()["message"] == "This pass is no longer valid."


@pytest.mark.api
def test_e2e_authenticated_visitor_gate_entry_and_seatserve_workflow(client_with_db):
    client, _ = client_with_db

    # 1. Visitor registers with accessible routing -> receives JWT and digital pass
    r_reg = client.post(
        "/api/auth/register",
        json={
            "email": "e2e.visitor@example.com",
            "password": "StrongPassword!123",
            "display_name": "Kavya Rao",
            "venue_id": "kaveri-arena",
            "requires_accessible": True,
        },
    )
    assert r_reg.status_code == 201
    vis_tok = r_reg.json()["access_token"]
    vis_id = r_reg.json()["user"]["id"]

    # 2. Visitor opens digital pass & QR
    tickets = client.get("/api/tickets", headers=_bearer(vis_tok)).json()
    assert len(tickets) == 1
    my_ticket = tickets[0]
    qr = client.get(f"/api/tickets/{my_ticket['id']}/qr", headers=_bearer(vis_tok)).json()

    # 3. Visitor receives eligible accessible GateFlow recommendation
    rec = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"reserve_allocation": True},
        headers=_bearer(vis_tok),
    ).json()
    assert rec["has_recommendation"] is True
    rec_gate_id = rec["recommended_gate"]["gate"]["id"]
    assert rec["recommended_gate"]["gate"]["is_accessible"] is True

    # 4. Gate staff validates pass -> admitted, then duplicate rejected
    stf_tok, _ = _login(client, "staff.kaveri@arena360.demo")
    v1 = client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": rec_gate_id, "ticket_ref_or_token": qr["qr_token"]},
        headers=_bearer(stf_tok),
    ).json()
    assert v1["valid"] is True
    assert v1["message"] == "You're all set. Enjoy your visit!"

    v2 = client.post(
        "/api/tickets/validate",
        json={"venue_id": "kaveri-arena", "gate_id": rec_gate_id, "ticket_ref_or_token": my_ticket["pass_code"]},
        headers=_bearer(stf_tok),
    ).json()
    assert v2["valid"] is False
    assert v2["message"] == "This pass has already been used."

    # Validation audit log recorded both attempts
    adm_tok, _ = _login(client, "admin.kaveri@arena360.demo")
    logs = client.get("/api/admin/venues/kaveri-arena/ticket-validations", headers=_bearer(adm_tok)).json()
    assert len(logs) >= 2

    # 5. Authenticated visitor orders food -> vendor prepares -> runner delivers -> visitor sees delivered
    chk = client.post(
        "/api/checkouts",
        json={
            "venue_id": "kaveri-arena",
            "user_id": vis_id,
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "idempotency_key": "e2e-m5-order",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_bearer(vis_tok),
    )
    assert chk.status_code == 201
    order_id = chk.json()["orders"][0]["id"]

    ven_tok, _ = _login(client, "vendor.v-st-1@arena360.demo")
    assert client.patch(f"/api/vendors/v-st-1/orders/{order_id}/status", json={"status": "accepted"}, headers=_bearer(ven_tok)).status_code == 200
    assert client.patch(f"/api/vendors/v-st-1/orders/{order_id}/status", json={"status": "preparing"}, headers=_bearer(ven_tok)).status_code == 200
    assert client.patch(f"/api/vendors/v-st-1/orders/{order_id}/status", json={"status": "ready"}, headers=_bearer(ven_tok)).status_code == 200
    assign = client.post(f"/api/orders/{order_id}/assign-runner", json={"runner_id": "run-kva-1"}, headers=_bearer(ven_tok))
    assert assign.status_code == 200
    del_id = assign.json()["delivery"]["id"]

    run_tok, _ = _login(client, "runner.kaveri@arena360.demo")
    assert client.patch(f"/api/deliveries/{del_id}/status", json={"status": "en_route"}, headers=_bearer(run_tok)).status_code == 200
    assert client.patch(f"/api/deliveries/{del_id}/status", json={"status": "delivered"}, headers=_bearer(run_tok)).status_code == 200

    final_ord = client.get(f"/api/orders/{order_id}", headers=_bearer(vis_tok)).json()
    assert final_ord["status"] == "delivered"
