from decimal import Decimal
from fastapi.testclient import TestClient
import pytest

from app.database import get_db
from app.main import app


@pytest.fixture()
def api_client(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.mark.api
def test_health_and_venue_endpoints(api_client):
    # 1. GET /health (overridden DB check uses isolated test session)
    res = api_client.get("/health")
    assert res.status_code == 200
    health = res.json()
    assert health["status"] == "ok"
    assert health["database"] == "connected"
    assert health["is_demo"] is True

    # 2. GET /api/venues
    res = api_client.get("/api/venues")
    assert res.status_code == 200
    venues = res.json()
    assert len(venues) == 5
    assert {v["id"] for v in venues} == {
        "kaveri-arena",
        "neela-lagoon",
        "aravalli-park",
        "bayview-resort",
        "deccan-pavilion",
    }

    # 3. GET /api/venues/{venue_id}
    res = api_client.get("/api/venues/neela-lagoon")
    assert res.status_code == 200
    detail = res.json()
    assert detail["name"] == "Neela Lagoon Water Park"
    assert detail["city"] == "Goa"
    assert "password" not in res.text.lower()
    assert len(detail["gates"]) == 3
    assert len(detail["delivery_locations"]) == 4

    # 4. GET /api/venues/{venue_id}/gates
    res = api_client.get("/api/venues/kaveri-arena/gates")
    assert res.status_code == 200
    gates_payload = res.json()
    assert gates_payload["recommended_gate_id"] == "gate-c"
    assert gates_payload["accessible_gate_id"] == "gate-c"
    assert len(gates_payload["gates"]) == 4

    # 5. GET /api/venues/{venue_id}/vendors
    res = api_client.get("/api/venues/kaveri-arena/vendors")
    assert res.status_code == 200
    assert len(res.json()["vendors"]) == 3

    # 6. GET /api/venues/{venue_id}/delivery-locations
    res = api_client.get("/api/venues/neela-lagoon/delivery-locations")
    assert res.status_code == 200
    loc_types = {loc["location_type"] for loc in res.json()["delivery_locations"]}
    assert loc_types == {"cabana", "lounger", "table", "delivery_zone"}

    # 7. GET /api/vendors/{vendor_id}/menu
    res = api_client.get("/api/vendors/v-st-1/menu")
    assert res.status_code == 200
    menu_payload = res.json()
    assert menu_payload["vendor_name"] == "Namma Grill"
    assert Decimal(str(menu_payload["items"][0]["price_inr"])) == Decimal("360.00")


@pytest.mark.api
def test_validation_cors_and_404_responses(api_client):
    assert api_client.get("/api/venues/nonexistent-venue").status_code == 404
    assert api_client.get("/api/vendors/nonexistent-vendor/menu").status_code == 404
    assert api_client.get("/api/venues/invalid!slug").status_code == 422

    res = api_client.get("/api/venues", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
