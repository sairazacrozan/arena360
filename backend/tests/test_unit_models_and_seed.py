from decimal import Decimal
from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    DeliveryLocation,
    EntranceGate,
    GateQueueSnapshot,
    MenuItem,
    OrderItem,
    Vendor,
    Venue,
)
from app.services import venue_service
from seed import seed_database

BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_alembic_upgrade_and_downgrade_roundtrip(tmp_path):
    db_file = tmp_path / "alembic_roundtrip.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    eng = create_engine(db_url)
    tables = set(inspect(eng).get_table_names())
    assert {
        "venues",
        "users",
        "entrance_gates",
        "gate_queue_snapshots",
        "tickets",
        "ticket_gate_eligibilities",
        "congestion_alerts",
        "vendors",
        "menu_items",
        "delivery_locations",
        "food_orders",
        "order_items",
        "delivery_runners",
        "deliveries",
        "shuttles",
        "shuttle_reservations",
        "parking_locations",
    }.issubset(tables)
    eng.dispose()

    command.downgrade(alembic_cfg, "base")
    eng_after = create_engine(db_url)
    tables_after = set(inspect(eng_after).get_table_names())
    assert "venues" not in tables_after
    eng_after.dispose()


def test_seed_is_idempotent(isolated_session_factory):
    TestingSessionLocal, _ = isolated_session_factory
    with TestingSessionLocal() as db:
        first = seed_database(db)
        second = seed_database(db)
        assert first == second
        assert db.scalar(select(func.count()).select_from(Venue)) == 5
        assert db.scalar(select(func.count()).select_from(EntranceGate)) == 14
        assert db.scalar(select(func.count()).select_from(Vendor)) == 11
        assert db.scalar(select(func.count()).select_from(MenuItem)) == 15
        assert db.scalar(select(func.count()).select_from(DeliveryLocation)) == 16
        assert db.scalar(select(func.count()).select_from(GateQueueSnapshot)) == 14


def test_cross_venue_and_value_constraints(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    with TestingSessionLocal() as db:
        # Cross-venue vendor/menu link must fail
        db.add(
            MenuItem(
                id="bad-cross-venue-item",
                venue_id="neela-lagoon",
                vendor_id="v-st-1",
                name="Cross Venue Dish",
                category="Hot Mains",
                price_inr=Decimal("100.00"),
                prep_time_mins=5,
                description="Invalid",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Negative price must fail
        db.add(
            MenuItem(
                id="bad-price-item",
                venue_id="kaveri-arena",
                vendor_id="v-st-1",
                name="Negative Price Dish",
                category="Hot Mains",
                price_inr=Decimal("-10.00"),
                prep_time_mins=5,
                description="Invalid",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Invalid quantity must fail
        db.add(
            OrderItem(
                venue_id="kaveri-arena",
                order_id="SS-4821",
                menu_item_id="st-food-1",
                quantity=0,
                unit_price_inr=Decimal("360.00"),
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Negative queue length must fail
        db.add(
            EntranceGate(
                id="bad-gate",
                venue_id="kaveri-arena",
                name="Bad Gate",
                short_name="Bad",
                zone="Test",
                operating_status="Optimal",
                queue_length=-1,
                wait_minutes=2,
                processing_rate_per_min=10,
                open_counters=1,
                total_counters=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()


def test_venue_service_queries_and_gate_recommendation_guard(seeded_session_factory):
    TestingSessionLocal, _ = seeded_session_factory
    with TestingSessionLocal() as db:
        venues = venue_service.list_venues(db)
        assert len(venues) == 5

        detail = venue_service.get_venue_detail(db, "neela-lagoon")
        assert detail.city == "Goa"
        assert len(detail.delivery_locations) == 4

        gates = venue_service.list_venue_gates(db, "kaveri-arena")
        assert gates.recommended_gate_id == "gate-c"
        assert gates.accessible_gate_id == "gate-c"

        menu = venue_service.get_vendor_menu(db, "v-st-1")
        assert menu.vendor_name == "Namma Grill"
        assert menu.items[0].price_inr == Decimal("360.00")

        with pytest.raises(HTTPException) as exc:
            venue_service.get_venue_detail(db, "missing-venue")
        assert exc.value.status_code == 404
