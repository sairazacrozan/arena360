from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from app.database import get_db
from app.main import app
from app.models import FoodOrder, MenuItem, User
from app.security import create_access_token

IST = timezone(timedelta(hours=5, minutes=30))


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


def _bearer_for_user(user_id: str, role: str, venue_id: str, vendor_id=None, runner_id=None):
    token, _ = create_access_token(
        User(
            id=user_id,
            venue_id=venue_id,
            display_name=user_id,
            role=role,
            vendor_id=vendor_id,
            runner_id=runner_id,
        )
    )
    return {"Authorization": f"Bearer {token}"}


def _venue_from_id(prefix_id: str) -> str:
    if "nl" in prefix_id or "wp" in prefix_id:
        return "neela-lagoon"
    if "ap" in prefix_id:
        return "aravalli-park"
    if "rs" in prefix_id:
        return "bayview-resort"
    if "ev" in prefix_id:
        return "deccan-pavilion"
    return "kaveri-arena"


def _visitor_headers(user_id="usr-kva-1"):
    return _bearer_for_user(user_id, "visitor", _venue_from_id(user_id))


def _vendor_headers(vendor_id="v-st-1"):
    return _bearer_for_user(f"usr-{vendor_id}", "vendor", _venue_from_id(vendor_id), vendor_id=vendor_id)


def _runner_headers(runner_id="run-kva-1"):
    return _bearer_for_user(f"usr-{runner_id}", "runner", _venue_from_id(runner_id), runner_id=runner_id)


def _future_neela_ist_slot() -> str:
    """Return a future ISO timestamp guaranteed inside Neela Lagoon hours (09:30–19:00 IST)."""
    now_ist = datetime.now(IST)
    candidate = now_ist.replace(hour=14, minute=30, second=0, microsecond=0)
    if candidate <= now_ist + timedelta(minutes=15):
        candidate = candidate + timedelta(days=1)
    return candidate.isoformat()


def _outside_hours_neela_ist_slot() -> str:
    """Return a future ISO timestamp outside Neela Lagoon hours (22:30 IST)."""
    now_ist = datetime.now(IST)
    candidate = now_ist.replace(hour=22, minute=30, second=0, microsecond=0)
    if candidate <= now_ist + timedelta(minutes=15):
        candidate = candidate + timedelta(days=1)
    return candidate.isoformat()


@pytest.mark.api
def test_order_creation_server_pricing_and_idempotency(client_with_db):
    client, _ = client_with_db
    payload = {
        "venue_id": "kaveri-arena",
        "user_id": "usr-kva-1",
        "vendor_id": "v-st-1",
        "delivery_location_id": "loc-st-1",
        "delivery_mode": "immediate",
        "customer_note": "Extra napkins please",
        "idempotency_key": "checkout-idem-001",
        "items": [{"menu_item_id": "st-food-1", "quantity": 2}],
    }

    res1 = client.post("/api/orders", json=payload, headers=_visitor_headers())
    assert res1.status_code == 201
    order1 = res1.json()
    assert order1["status"] == "pending"
    assert order1["status_message"] == "Your order has been received."
    assert Decimal(str(order1["total_inr"])) == Decimal("720.00")
    assert order1["can_cancel"] is True
    assert order1["order_reference"].startswith("A360-")

    # Duplicate checkout with same idempotency_key returns existing order without duplicating
    res2 = client.post("/api/orders", json=payload, headers=_visitor_headers())
    assert res2.status_code == 200
    assert res2.json()["id"] == order1["id"]
    assert res2.json()["order_reference"] == order1["order_reference"]


@pytest.mark.api
def test_order_validation_rejects_bad_items_locations_cross_venue_and_mixed_vendors(client_with_db):
    client, TestingSessionLocal = client_with_db

    # Unavailable item
    with TestingSessionLocal() as db:
        item = db.get(MenuItem, "st-food-1")
        item.is_available = False
        db.commit()

    res_unavail = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_visitor_headers(),
    )
    assert res_unavail.status_code == 400

    with TestingSessionLocal() as db:
        item = db.get(MenuItem, "st-food-1")
        item.is_available = True
        db.commit()

    # Invalid item
    res_bad_item = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "missing-item", "quantity": 1}],
        },
        headers=_visitor_headers(),
    )
    assert res_bad_item.status_code == 400

    # Mixed-vendor order
    res_mixed = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "items": [
                {"menu_item_id": "st-food-1", "quantity": 1},
                {"menu_item_id": "st-food-2", "quantity": 1},  # belongs to v-st-2
            ],
        },
        headers=_visitor_headers(),
    )
    assert res_mixed.status_code == 400
    assert "same kitchen" in res_mixed.json()["detail"].lower()

    # Cross-venue delivery location
    res_cross_loc = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-wp-1",  # belongs to neela-lagoon
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_visitor_headers(),
    )
    assert res_cross_loc.status_code == 400


@pytest.mark.api
def test_scheduled_delivery_validation(client_with_db):
    client, _ = client_with_db

    # Past time rejected
    past_iso = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    res_past = client.post(
        "/api/orders",
        json={
            "venue_id": "neela-lagoon",
            "user_id": "usr-nl-1",
            "vendor_id": "v-wp-1",
            "delivery_location_id": "loc-wp-1",
            "delivery_mode": "scheduled",
            "scheduled_at": past_iso,
            "items": [{"menu_item_id": "wp-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-nl-1"),
    )
    assert res_past.status_code == 400

    # Outside operating hours rejected
    res_closed_hrs = client.post(
        "/api/orders",
        json={
            "venue_id": "neela-lagoon",
            "user_id": "usr-nl-1",
            "vendor_id": "v-wp-1",
            "delivery_location_id": "loc-wp-1",
            "delivery_mode": "scheduled",
            "scheduled_at": _outside_hours_neela_ist_slot(),
            "items": [{"menu_item_id": "wp-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-nl-1"),
    )
    assert res_closed_hrs.status_code == 400

    # Valid future IST time inside operating hours succeeds & appears under scheduled_orders
    res_ok = client.post(
        "/api/orders",
        json={
            "venue_id": "neela-lagoon",
            "user_id": "usr-nl-1",
            "vendor_id": "v-wp-1",
            "delivery_location_id": "loc-wp-1",
            "delivery_mode": "scheduled",
            "scheduled_at": _future_neela_ist_slot(),
            "items": [{"menu_item_id": "wp-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-nl-1"),
    )
    assert res_ok.status_code == 201
    created = res_ok.json()
    assert created["delivery_mode"] == "scheduled"
    assert "IST" in created["scheduled_for_label"]

    res_vendor = client.get("/api/vendors/v-wp-1/orders", headers=_vendor_headers("v-wp-1"))
    assert res_vendor.status_code == 200
    assert any(o["id"] == created["id"] for o in res_vendor.json()["scheduled_orders"])


@pytest.mark.api
def test_role_ownership_and_cancellation_rules(client_with_db):
    client, _ = client_with_db

    # Missing auth headers rejected
    res_unauth = client.get("/api/orders")
    assert res_unauth.status_code == 401

    # Create order for usr-kva-1
    res_create = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-kva-1"),
    )
    assert res_create.status_code == 201
    order_id = res_create.json()["id"]

    # Another visitor cannot view or cancel
    assert client.get(f"/api/orders/{order_id}", headers=_visitor_headers("usr-nl-1")).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=_visitor_headers("usr-nl-1")).status_code == 403

    # Another vendor cannot mutate
    assert (
        client.patch(
            f"/api/vendors/v-st-2/orders/{order_id}/status",
            json={"status": "accepted"},
            headers=_vendor_headers("v-st-2"),
        ).status_code
        == 403
    )

    # Invalid status jump (pending -> ready) rejected
    assert (
        client.patch(
            f"/api/vendors/v-st-1/orders/{order_id}/status",
            json={"status": "ready"},
            headers=_vendor_headers("v-st-1"),
        ).status_code
        == 409
    )

    # Accept -> Preparing -> cancellation now blocked!
    assert (
        client.patch(
            f"/api/vendors/v-st-1/orders/{order_id}/status",
            json={"status": "accepted"},
            headers=_vendor_headers("v-st-1"),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/vendors/v-st-1/orders/{order_id}/status",
            json={"status": "preparing"},
            headers=_vendor_headers("v-st-1"),
        ).status_code
        == 200
    )
    res_cancel_blocked = client.post(f"/api/orders/{order_id}/cancel", headers=_visitor_headers("usr-kva-1"))
    assert res_cancel_blocked.status_code == 409

    # Create a second order and cancel while pending
    res_create2 = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-2",
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-kva-1"),
    )
    order2_id = res_create2.json()["id"]
    res_cancelled = client.post(f"/api/orders/{order2_id}/cancel", headers=_visitor_headers("usr-kva-1"))
    assert res_cancelled.status_code == 200
    assert res_cancelled.json()["status"] == "cancelled"
    assert res_cancelled.json()["can_cancel"] is False


@pytest.mark.api
def test_end_to_end_order_vendor_runner_visitor_flow(client_with_db):
    client, _ = client_with_db

    # 1. Visitor places order
    res_create = client.post(
        "/api/orders",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "vendor_id": "v-st-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "items": [{"menu_item_id": "st-food-1", "quantity": 1}],
        },
        headers=_visitor_headers("usr-kva-1"),
    )
    assert res_create.status_code == 201
    order_id = res_create.json()["id"]

    # 2. Vendor accepts -> prepares -> marks ready
    r_acc = client.patch(
        f"/api/vendors/v-st-1/orders/{order_id}/status",
        json={"status": "accepted"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_acc.status_code == 200 and r_acc.json()["status"] == "accepted"

    r_prep = client.patch(
        f"/api/vendors/v-st-1/orders/{order_id}/status",
        json={"status": "preparing"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_prep.status_code == 200 and r_prep.json()["status"] == "preparing"

    r_ready = client.patch(
        f"/api/vendors/v-st-1/orders/{order_id}/status",
        json={"status": "ready"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_ready.status_code == 200 and r_ready.json()["status"] == "ready"

    # Cross-venue runner rejected
    r_bad_runner = client.post(
        f"/api/orders/{order_id}/assign-runner",
        json={"runner_id": "run-nl-1"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_bad_runner.status_code == 400

    # 3. Assign runner from same venue
    r_assign = client.post(
        f"/api/orders/{order_id}/assign-runner",
        json={"runner_id": "run-kva-1"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_assign.status_code == 200
    delivery_id = r_assign.json()["delivery"]["id"]

    # Duplicate runner assignment rejected
    r_dup_assign = client.post(
        f"/api/orders/{order_id}/assign-runner",
        json={"runner_id": "run-kva-1"},
        headers=_vendor_headers("v-st-1"),
    )
    assert r_dup_assign.status_code == 409

    # Wrong runner cannot collect
    assert (
        client.patch(
            f"/api/deliveries/{delivery_id}/status",
            json={"status": "en_route"},
            headers=_runner_headers("run-nl-1"),
        ).status_code
        == 403
    )

    # 4. Runner collects -> delivers
    r_collect = client.patch(
        f"/api/deliveries/{delivery_id}/status",
        json={"status": "en_route"},
        headers=_runner_headers("run-kva-1"),
    )
    assert r_collect.status_code == 200 and r_collect.json()["status"] == "en_route"

    r_deliver = client.patch(
        f"/api/deliveries/{delivery_id}/status",
        json={"status": "delivered"},
        headers=_runner_headers("run-kva-1"),
    )
    assert r_deliver.status_code == 200 and r_deliver.json()["status"] == "delivered"

    # 5. Visitor sees delivered status
    r_visitor = client.get(f"/api/orders/{order_id}", headers=_visitor_headers("usr-kva-1"))
    assert r_visitor.status_code == 200
    final_order = r_visitor.json()
    assert final_order["status"] == "delivered"
    assert final_order["status_message"] == "Delivered. Enjoy your meal!"
    assert final_order["delivered_at"] is not None

    # Runner list shows completed delivery
    r_runner_list = client.get("/api/runners/run-kva-1/deliveries", headers=_runner_headers("run-kva-1"))
    assert r_runner_list.status_code == 200
    assert any(d["id"] == delivery_id for d in r_runner_list.json()["completed_deliveries"])


@pytest.mark.api
def test_multivendor_checkout_splits_orders_computes_totals_and_is_idempotent(client_with_db):
    client, _ = client_with_db
    payload = {
        "venue_id": "kaveri-arena",
        "user_id": "usr-kva-1",
        "delivery_location_id": "loc-st-1",
        "delivery_mode": "immediate",
        "customer_note": "Keep cold drinks sealed",
        "idempotency_key": "multi-checkout-001",
        "items": [
            {"menu_item_id": "st-food-4", "quantity": 2},  # Concourse Brews v-st-3: 2 * 150 = 300
            {"menu_item_id": "st-food-1", "quantity": 1},  # Namma Grill v-st-1: 1 * 360 = 360
            {"menu_item_id": "st-food-2", "quantity": 1},  # Terrace Spice Kitchen v-st-2: 310
            {"menu_item_id": "st-food-3", "quantity": 1},  # Terrace Spice Kitchen v-st-2: 260 -> 570
        ],
    }

    res1 = client.post("/api/checkouts", json=payload, headers=_visitor_headers("usr-kva-1"))
    assert res1.status_code == 201
    data = res1.json()
    assert data["checkout_reference"].startswith("CHK-KAV-")
    assert data["vendor_count"] == 3
    assert Decimal(str(data["combined_total_inr"])) == Decimal("1230.00")

    orders_by_vendor = {ord_item["vendor_id"]: ord_item for ord_item in data["orders"]}
    assert set(orders_by_vendor.keys()) == {"v-st-1", "v-st-2", "v-st-3"}
    assert Decimal(str(orders_by_vendor["v-st-3"]["total_inr"])) == Decimal("300.00")
    assert [i["menu_item_id"] for i in orders_by_vendor["v-st-3"]["items"]] == ["st-food-4"]
    assert Decimal(str(orders_by_vendor["v-st-1"]["total_inr"])) == Decimal("360.00")
    assert [i["menu_item_id"] for i in orders_by_vendor["v-st-1"]["items"]] == ["st-food-1"]
    assert Decimal(str(orders_by_vendor["v-st-2"]["total_inr"])) == Decimal("570.00")
    assert {i["menu_item_id"] for i in orders_by_vendor["v-st-2"]["items"]} == {"st-food-2", "st-food-3"}

    for ord_item in data["orders"]:
        assert ord_item["checkout_reference"] == data["checkout_reference"]

    # Idempotent replay must return exact same split orders with 200 OK
    res2 = client.post("/api/checkouts", json=payload, headers=_visitor_headers("usr-kva-1"))
    assert res2.status_code == 200
    replay = res2.json()
    assert replay["checkout_reference"] == data["checkout_reference"]
    assert [o["id"] for o in replay["orders"]] == [o["id"] for o in data["orders"]]

    # Each vendor sees ONLY its own order & items
    v1_orders = client.get("/api/vendors/v-st-1/orders", headers=_vendor_headers("v-st-1")).json()
    v1_target = next(o for o in v1_orders["immediate_orders"] if o["id"] == orders_by_vendor["v-st-1"]["id"])
    assert [i["menu_item_id"] for i in v1_target["items"]] == ["st-food-1"]

    v3_orders = client.get("/api/vendors/v-st-3/orders", headers=_vendor_headers("v-st-3")).json()
    v3_target = next(o for o in v3_orders["immediate_orders"] if o["id"] == orders_by_vendor["v-st-3"]["id"])
    assert [i["menu_item_id"] for i in v3_target["items"]] == ["st-food-4"]

    # Independent lifecycle: v-st-3 advances and assigns runner while v-st-1 cancels before prep
    o3_id = orders_by_vendor["v-st-3"]["id"]
    o1_id = orders_by_vendor["v-st-1"]["id"]

    assert client.patch(f"/api/vendors/v-st-3/orders/{o3_id}/status", json={"status": "accepted"}, headers=_vendor_headers("v-st-3")).status_code == 200
    assert client.patch(f"/api/vendors/v-st-3/orders/{o3_id}/status", json={"status": "preparing"}, headers=_vendor_headers("v-st-3")).status_code == 200
    assert client.patch(f"/api/vendors/v-st-3/orders/{o3_id}/status", json={"status": "ready"}, headers=_vendor_headers("v-st-3")).status_code == 200
    r_assign = client.post(f"/api/orders/{o3_id}/assign-runner", json={"runner_id": "run-kva-1"}, headers=_vendor_headers("v-st-3"))
    assert r_assign.status_code == 200
    del_id = r_assign.json()["delivery"]["id"]
    assert client.patch(f"/api/deliveries/{del_id}/status", json={"status": "en_route"}, headers=_runner_headers("run-kva-1")).status_code == 200
    assert client.patch(f"/api/deliveries/{del_id}/status", json={"status": "delivered"}, headers=_runner_headers("run-kva-1")).status_code == 200

    # Cancel v-st-1 order independently
    r_cancel = client.post(f"/api/orders/{o1_id}/cancel", headers=_visitor_headers("usr-kva-1"))
    assert r_cancel.status_code == 200 and r_cancel.json()["status"] == "cancelled"

    # Visitor sees both updated statuses under the shared checkout reference
    visitor_orders = client.get("/api/orders?venue_id=kaveri-arena&user_id=usr-kva-1", headers=_visitor_headers("usr-kva-1")).json()
    by_id = {o["id"]: o for o in visitor_orders}
    assert by_id[o3_id]["status"] == "delivered"
    assert by_id[o1_id]["status"] == "cancelled"
    assert by_id[orders_by_vendor["v-st-2"]["id"]]["status"] == "pending"


@pytest.mark.api
def test_multivendor_checkout_prevents_partial_creation_on_error(client_with_db):
    client, TestingSessionLocal = client_with_db

    with TestingSessionLocal() as db:
        before_count = db.scalar(select(func.count()).select_from(FoodOrder))

    # Mix valid item (st-food-1) with cross-venue item (wp-food-1)
    bad_res = client.post(
        "/api/checkouts",
        json={
            "venue_id": "kaveri-arena",
            "user_id": "usr-kva-1",
            "delivery_location_id": "loc-st-1",
            "delivery_mode": "immediate",
            "idempotency_key": "multi-partial-fail-001",
            "items": [
                {"menu_item_id": "st-food-1", "quantity": 1},
                {"menu_item_id": "wp-food-1", "quantity": 1},
            ],
        },
        headers=_visitor_headers("usr-kva-1"),
    )
    assert bad_res.status_code == 400

    with TestingSessionLocal() as db:
        after_count = db.scalar(select(func.count()).select_from(FoodOrder))
    assert after_count == before_count


@pytest.mark.api
def test_all_fifteen_menu_items_across_five_venues_can_checkout(client_with_db):
    client, _ = client_with_db
    venues = client.get("/api/venues").json()
    assert len(venues) == 5

    total_items_tested = 0
    for idx, v in enumerate(venues):
        detail = client.get(f"/api/venues/{v['id']}").json()
        vendors = client.get(f"/api/venues/{v['id']}/vendors").json()["vendors"]
        location_id = detail["delivery_locations"][0]["id"]
        visitor_id = detail["visitor_id"]

        checkout_items = []
        expected_total = Decimal("0.00")
        for vendor in vendors:
            menu = client.get(f"/api/vendors/{vendor['id']}/menu").json()
            for item in menu["items"]:
                checkout_items.append({"menu_item_id": item["id"], "quantity": 1})
                expected_total += Decimal(str(item["price_inr"]))
                total_items_tested += 1

        res = client.post(
            "/api/checkouts",
            json={
                "venue_id": v["id"],
                "user_id": visitor_id,
                "delivery_location_id": location_id,
                "delivery_mode": "immediate",
                "idempotency_key": f"all-venues-{idx}",
                "items": checkout_items,
            },
            headers=_visitor_headers(visitor_id),
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["vendor_count"] == len(vendors)
        assert Decimal(str(body["combined_total_inr"])) == expected_total

    assert total_items_tested == 15
