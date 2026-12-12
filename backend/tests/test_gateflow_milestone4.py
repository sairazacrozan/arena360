from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models import (
    CongestionAlert,
    EntranceGate,
    GateQueueSnapshot,
    GateRedistributionAllocation,
    TicketGateEligibility,
    User,
)
from app.security import create_access_token
from app.services import gateflow_service


@pytest.fixture()
def client_with_db(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory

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


def _admin_headers(admin_id="adm-kaveri-1", venue_id="kaveri-arena"):
    token, _ = create_access_token(
        User(id=admin_id, venue_id=venue_id, display_name="Admin", role="admin")
    )
    return {"Authorization": f"Bearer {token}"}


def _visitor_headers(visitor_id="usr-kva-1", venue_id="kaveri-arena"):
    token, _ = create_access_token(
        User(id=visitor_id, venue_id=venue_id, display_name="Visitor", role="visitor")
    )
    return {"Authorization": f"Bearer {token}"}


def test_queue_estimation_zero_capacity_closed_and_classification():
    cap_open = gateflow_service.calculate_processing_capacity(4, 6.0, "Optimal")
    assert cap_open == 24.0
    assert gateflow_service.calculate_estimated_wait(48, cap_open, "Optimal") == 2.0

    # Zero counters -> 0 capacity, None wait (never 0 minutes)
    cap_zero = gateflow_service.calculate_processing_capacity(0, 6.0, "Optimal")
    assert cap_zero == 0.0
    assert gateflow_service.calculate_estimated_wait(40, cap_zero, "Optimal") is None

    # Closed gate -> 0 capacity, None wait (never 0 minutes)
    cap_closed = gateflow_service.calculate_processing_capacity(4, 6.0, "Closed")
    assert cap_closed == 0.0
    assert gateflow_service.calculate_estimated_wait(10, cap_closed, "Closed") is None

    # Classification thresholds: low, moderate, high, critical
    assert gateflow_service.classify_congestion(3.0, 30, 300, "Optimal") == "low"
    assert gateflow_service.classify_congestion(7.5, 90, 300, "Moderate") == "moderate"
    assert gateflow_service.classify_congestion(12.0, 150, 300, "Busy") == "high"
    assert gateflow_service.classify_congestion(18.0, 270, 300, "High Load") == "critical"
    assert gateflow_service.classify_congestion(None, 20, 300, "Closed") == "unavailable"


def test_deterministic_forecasting_horizons_and_confidence():
    # Insufficient history -> low confidence
    now = datetime.now(timezone.utc)
    one_snap = [
        GateQueueSnapshot(
            venue_id="kaveri-arena",
            gate_id="gate-c",
            queue_length=40,
            estimated_wait_minutes=2,
            processing_rate_per_min=36,
            arrival_rate_per_min=20.0,
            active_counters=6,
            recorded_at=now,
        )
    ]
    rate_low, conf_low, _ = gateflow_service.compute_smoothed_arrival_rate(one_snap, 22.0)
    assert rate_low == 22.0
    assert conf_low == "low"

    # Sufficient history (>= 3 snapshots) -> moderate confidence EMA
    three_snaps = [
        GateQueueSnapshot(
            venue_id="kaveri-arena",
            gate_id="gate-c",
            queue_length=40,
            estimated_wait_minutes=2,
            processing_rate_per_min=30,
            arrival_rate_per_min=r,
            active_counters=5,
            recorded_at=now - timedelta(minutes=10 - idx * 3),
        )
        for idx, r in enumerate([20.0, 26.0, 34.0])
    ]
    rate_mod, conf_mod, _ = gateflow_service.compute_smoothed_arrival_rate(three_snaps, 22.0)
    assert conf_mod == "moderate"
    assert 20.0 < rate_mod <= 34.0

    forecasts = gateflow_service.compute_forecasts(
        effective_queue=60,
        arrival_rate=34.0,
        capacity=30.0,
        queue_capacity=300,
        operating_status="Moderate",
        base_confidence=conf_mod,
    )
    assert [f.horizon_minutes for f in forecasts] == [5, 15, 30]
    assert forecasts[0].predicted_queue_length == 80
    assert forecasts[1].predicted_queue_length == 120
    assert forecasts[2].predicted_queue_length == 180


@pytest.mark.api
def test_eligibility_accessibility_stale_cross_venue_and_no_gate(client_with_db):
    client, TestingSessionLocal = client_with_db

    # Cross-venue ticket rejection on gateflow and gate-recommendations
    r_bad_tkt = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"ticket_id": "wp-pass-1", "reserve_allocation": False},
        headers=_visitor_headers("usr-kva-1", "kaveri-arena"),
    )
    assert r_bad_tkt.status_code == 400

    # Cross-venue gate rejection on forecast
    r_bad_gate = client.get("/api/venues/kaveri-arena/gates/wp-gate-cabana/forecast")
    assert r_bad_gate.status_code == 400

    # Accessible recommendation skips non-accessible East Woodland Gate on Aravalli Park
    r_acc = client.post(
        "/api/venues/aravalli-park/gate-recommendations",
        json={
            "ticket_id": "ap-pass-1",
            "require_accessible": True,
            "reserve_allocation": False,
        },
        headers=_visitor_headers("usr-ap-1", "aravalli-park"),
    )
    assert r_acc.status_code == 200
    acc_body = r_acc.json()
    assert acc_body["has_recommendation"] is True
    assert acc_body["recommended_gate"]["gate"]["id"] == "ap-gate-north"
    assert acc_body["recommended_gate"]["gate"]["is_accessible"] is True

    # Stale telemetry excludes gate-c and falls back to gate-b
    with TestingSessionLocal() as db:
        gc = db.get(EntranceGate, "gate-c")
        gc.last_telemetry_at = datetime.now(timezone.utc) - timedelta(minutes=25)
        db.commit()

    r_stale = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"ticket_id": "tkt-90421", "reserve_allocation": False},
        headers=_visitor_headers("usr-kva-1", "kaveri-arena"),
    )
    assert r_stale.status_code == 200
    stale_body = r_stale.json()
    assert stale_body["has_recommendation"] is True
    assert stale_body["recommended_gate"]["gate"]["id"] == "gate-b"
    assert any(
        ex["gate_id"] == "gate-c" and ex["reason_code"] == "stale_telemetry"
        for ex in stale_body["excluded_gates"]
    )

    # Ticket eligibility + closed -> no suitable gate -> staff guidance
    with TestingSessionLocal() as db:
        gb = db.get(EntranceGate, "gate-b")
        gb.operating_status = "Closed"
        db.commit()

    r_none = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"ticket_id": "tkt-90421", "reserve_allocation": False},
        headers=_visitor_headers("usr-kva-1", "kaveri-arena"),
    )
    assert r_none.status_code == 200
    none_body = r_none.json()
    assert none_body["has_recommendation"] is False
    assert none_body["recommended_gate"] is None
    assert "contact venue staff" in none_body["headline"].lower()
    assert none_body["staff_guidance"] is not None

    # Restore eligibility / stale check confirms ticket_ineligible reason is present for gate-a
    assert any(
        ex["gate_id"] == "gate-a" and ex["reason_code"] == "ticket_ineligible"
        for ex in none_body["excluded_gates"]
    )


@pytest.mark.api
def test_redistribution_capacity_expiration_and_concurrency(client_with_db):
    client, TestingSessionLocal = client_with_db

    # Set Neela Lagoon gates so wp-gate-cabana has room for ONLY 10 more guests (cap 30, queue 20),
    # and wp-entry-main has larger capacity (cap 300, queue 120)
    with TestingSessionLocal() as db:
        cabana = db.get(EntranceGate, "wp-gate-cabana")
        cabana.queue_length = 20
        cabana.queue_capacity = 30
        cabana.last_telemetry_at = datetime.now(timezone.utc)

        main = db.get(EntranceGate, "wp-entry-main")
        main.queue_length = 120
        main.queue_capacity = 300
        main.last_telemetry_at = datetime.now(timezone.utc)

        # Insert an already-expired allocation on wp-gate-cabana that MUST NOT consume capacity
        db.add(
            GateRedistributionAllocation(
                venue_id="neela-lagoon",
                gate_id="wp-gate-cabana",
                allocated_visitors=50,
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=2),
            )
        )
        db.commit()

    def make_req(party_size):
        return client.post(
            "/api/venues/neela-lagoon/gate-recommendations",
            json={
                "ticket_id": "wp-pass-1",
                "party_size": party_size,
                "reserve_allocation": True,
            },
            headers=_visitor_headers("usr-nl-1", "neela-lagoon"),
        )

    # 3 concurrent requests of party_size=5 -> at most 2 can fit into wp-gate-cabana (20 + 10 = 30 cap),
    # the 3rd must overflow to wp-entry-main!
    with ThreadPoolExecutor(max_workers=3) as pool:
        responses = list(pool.map(make_req, [5, 5, 5]))

    assert all(r.status_code == 200 for r in responses)
    chosen_ids = [r.json()["recommended_gate"]["gate"]["id"] for r in responses]
    assert chosen_ids.count("wp-gate-cabana") <= 2
    assert "wp-entry-main" in chosen_ids

    with TestingSessionLocal() as db:
        cabana_alloc = db.scalar(
            select(func.coalesce(func.sum(GateRedistributionAllocation.allocated_visitors), 0)).where(
                GateRedistributionAllocation.gate_id == "wp-gate-cabana"
            )
        )
        assert cabana_alloc <= 10


@pytest.mark.api
def test_admin_permissions_env_restriction_and_alert_dedup(client_with_db, monkeypatch):
    client, TestingSessionLocal = client_with_db

    # Missing auth -> 401
    r_noauth = client.patch("/api/admin/gates/gate-c", json={"open_counters": 4})
    assert r_noauth.status_code == 401

    # Visitor role -> 403
    r_vis = client.patch(
        "/api/admin/gates/gate-c",
        json={"open_counters": 4},
        headers=_visitor_headers(),
    )
    assert r_vis.status_code == 403

    # Disabled by default when enable_demo_mutations is False
    settings = get_settings()
    monkeypatch.setattr(settings, "enable_demo_mutations", False)
    r_disabled = client.post(
        "/api/admin/venues/kaveri-arena/simulate-queues",
        json={"action": "reset"},
        headers=_admin_headers(),
    )
    assert r_disabled.status_code == 403

    # Production environment disables demo admin mutations -> 403 even if flag flipped
    monkeypatch.setattr(settings, "enable_demo_mutations", True)
    monkeypatch.setattr(settings, "environment", "production")
    r_prod = client.post(
        "/api/admin/venues/kaveri-arena/simulate-queues",
        json={"action": "reset"},
        headers=_admin_headers(),
    )
    assert r_prod.status_code == 403
    monkeypatch.setattr(settings, "environment", "development")

    # Deduplication: trigger surge twice -> still only 1 active critical_congestion alert for gate-b
    for _ in range(2):
        r_surge = client.post(
            "/api/admin/venues/kaveri-arena/simulate-queues",
            json={"action": "crowd_surge", "gate_id": "gate-b", "surge_guests": 140},
            headers=_admin_headers(),
        )
        assert r_surge.status_code == 200

    with TestingSessionLocal() as db:
        crit_count = db.scalar(
            select(func.count())
            .select_from(CongestionAlert)
            .where(
                CongestionAlert.venue_id == "kaveri-arena",
                CongestionAlert.gate_id == "gate-b",
                CongestionAlert.alert_type == "critical_congestion",
                CongestionAlert.is_active.is_(True),
            )
        )
        assert crit_count == 1


@pytest.mark.api
def test_e2e_congestion_alert_recommendation_and_counter_relief_across_all_venues(client_with_db, monkeypatch):
    client, _ = client_with_db
    monkeypatch.setattr(get_settings(), "enable_demo_mutations", True)

    # Verify GateFlow across all 5 seeded venues first
    venues = client.get("/api/venues").json()
    assert len(venues) == 5
    for v in venues:
        gf = client.get(f"/api/venues/{v['id']}/gateflow")
        assert gf.status_code == 200
        rec = client.post(
            f"/api/venues/{v['id']}/gate-recommendations",
            json={"reserve_allocation": False},
        )
        assert rec.status_code == 200
        assert rec.json()["has_recommendation"] is True

    # E2E Scenario on Kaveri Arena:
    # 1. Gate C becomes congested via admin surge
    r_surge = client.post(
        "/api/admin/venues/kaveri-arena/simulate-queues",
        json={"action": "crowd_surge", "gate_id": "gate-c", "surge_guests": 220},
        headers=_admin_headers(),
    )
    assert r_surge.status_code == 200
    surge_flow = r_surge.json()["gateflow"]
    gate_c = next(g for g in surge_flow["gates"] if g["id"] == "gate-c")

    # 2. GateFlow identifies increased waiting time and critical/high congestion
    assert gate_c["congestion_level"] in ("high", "critical")
    assert gate_c["estimated_wait_minutes"] > 6.0

    # 3. Admin dashboard receives an alert and acknowledges it
    alerts = client.get("/api/venues/kaveri-arena/congestion-alerts").json()
    c_alert = next((a for a in alerts if a["gate_id"] == "gate-c"), None)
    assert c_alert is not None
    r_ack = client.post(
        f"/api/admin/congestion-alerts/{c_alert['id']}/acknowledge",
        headers=_admin_headers(),
    )
    assert r_ack.status_code == 200 and r_ack.json()["is_acknowledged"] is True

    # 4. Eligible visitor receives a better alternative entrance recommendation (Gate B)
    r_rec = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"ticket_id": "tkt-90421", "reserve_allocation": True},
        headers=_visitor_headers("usr-kva-1", "kaveri-arena"),
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["recommended_gate"]["gate"]["id"] == "gate-b"

    # 5. Admin reduces pressure via redistribution + boosting processing rate on Gate C
    r_boost = client.patch(
        "/api/admin/gates/gate-c",
        json={"processing_rate_per_counter": 12.0, "queue_length": 72},
        headers=_admin_headers(),
    )
    assert r_boost.status_code == 200

    # 6. Updated queue estimates appear in the visitor GateFlow & forecast endpoints
    r_forecast = client.get("/api/venues/kaveri-arena/gates/gate-c/forecast")
    assert r_forecast.status_code == 200
    updated_c = r_forecast.json()["gate"]
    assert updated_c["estimated_wait_minutes"] == 1.0
    assert updated_c["congestion_level"] == "low"


@pytest.mark.api
def test_auto_simulated_telemetry_tick_and_worker_lifecycle(client_with_db, monkeypatch):
    import asyncio
    from app.services import telemetry_worker

    client, TestingSessionLocal = client_with_db

    # 1. Age all venue gates > 20 mins -> 15-min stale safety rule rejects all recommendations
    old_ts = datetime.now(timezone.utc) - timedelta(minutes=22)
    with TestingSessionLocal() as db:
        for gate in db.scalars(select(EntranceGate)):
            gate.last_telemetry_at = old_ts
        # Explicitly mark one gate as manual simulated stale sensor to verify preservation
        stale_gate = db.get(EntranceGate, "gate-b")
        stale_gate.telemetry_source = "simulated_stale_sensor"
        db.commit()

    rec_stale = client.post(
        "/api/venues/kaveri-arena/gate-recommendations",
        json={"reserve_allocation": False},
    )
    assert rec_stale.status_code == 200
    assert rec_stale.json()["has_recommendation"] is False
    assert "suitable entrance" in rec_stale.json()["headline"].lower()

    # 2. Disabled demo mode or production must NOT run background simulation ticks
    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "false")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        assert gateflow_service.run_simulated_telemetry_tick(db) == 0

    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "true")
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        assert gateflow_service.run_simulated_telemetry_tick(db) == 0

    # 3. In enabled development mode, tick refreshes all normal gates across all 5 venues
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("ENABLE_DEMO_MUTATIONS", "true")
    get_settings.cache_clear()
    with TestingSessionLocal() as db:
        updated = gateflow_service.run_simulated_telemetry_tick(db, rng_seed=42)
        assert updated >= 13  # All gates across 5 venues except explicit simulated_stale_sensor

        # Manual stale sensor stays stale; active gates are bounded & fresh
        b_gate = db.get(EntranceGate, "gate-b")
        assert b_gate.telemetry_source == "simulated_stale_sensor"
        for g in db.scalars(select(EntranceGate)):
            assert 0 <= g.queue_length <= g.queue_capacity
            if g.id != "gate-b":
                assert g.telemetry_source == "simulated_demo_auto"

    # All 5 venues now produce valid GateFlow recommendations
    for venue_id in (
        "kaveri-arena",
        "neela-lagoon",
        "aravalli-park",
        "bayview-resort",
        "deccan-pavilion",
    ):
        rec_ok = client.post(
            f"/api/venues/{venue_id}/gate-recommendations",
            json={"reserve_allocation": False},
        )
        assert rec_ok.status_code == 200
        assert rec_ok.json()["has_recommendation"] is True
        assert rec_ok.json()["data_freshness"] == "fresh"

    # 4. Background worker prevents duplicate tasks and shuts down gracefully
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(telemetry_worker, "_execute_tick_sync", lambda: 0)

    async def verify_worker():
        started_first = await telemetry_worker.start_telemetry_worker()
        started_second = await telemetry_worker.start_telemetry_worker()
        assert started_first is True
        assert started_second is False  # Duplicate worker prevented
        assert telemetry_worker.is_worker_running() is True
        await telemetry_worker.stop_telemetry_worker()
        assert telemetry_worker.is_worker_running() is False

    asyncio.run(verify_worker())
