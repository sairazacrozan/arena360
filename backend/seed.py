"""Idempotent Milestone 2 demonstration seed script for ARENA360.

Seeds all five fictional Indian venues (Kaveri Arena, Neela Lagoon Water Park,
Aravalli Adventure Park, Bayview Coastal Resort, and Deccan Live Pavilion) with
gates, queue snapshots, tickets, alerts, vendors, menu items (INR), delivery
locations, sample orders, runners, deliveries, shuttles, and parking zones.
"""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from app.config import get_settings
from app.database import SessionLocal, build_engine
from app.security import LOCAL_DEV_ENVIRONMENTS, generate_opaque_token, hash_password
from app.models import (
    CongestionAlert,
    Delivery,
    DeliveryLocation,
    DeliveryRunner,
    EntranceGate,
    FoodOrder,
    GateQueueSnapshot,
    MenuItem,
    OrderItem,
    ParkingLocation,
    Shuttle,
    ShuttleReservation,
    Ticket,
    TicketGateEligibility,
    User,
    Vendor,
    Venue,
)

IST = timezone(timedelta(hours=5, minutes=30))
DEMO_TIMESTAMP = datetime(2026, 12, 12, 11, 30, tzinfo=IST)


SEED_VENUES = [
    {
        "venue": {
            "id": "kaveri-arena",
            "slug": "kaveri-arena",
            "venue_type": "stadium",
            "type_label": "Stadium",
            "name": "Kaveri Arena",
            "city": "Bengaluru",
            "event_title": "South Asian Athletics & Evening Finals",
            "event_subtitle": "Championship Track & Field · 48,000 capacity",
            "hours_display": "Doors 15:30 · Main Session 18:00 IST",
            "opens_at_ist": "15:30",
            "closes_at_ist": "23:30",
            "countdown_label": "Main Session Starts",
            "time_saved_food_mins": 28,
            "time_saved_gate_mins": 15,
        },
        "visitor": {"id": "usr-kva-1", "display_name": "Aarav Mehta", "role": "visitor", "membership_tier": "Season Member"},
        "runner": {"id": "run-kva-1", "display_name": "Karthik Rao"},
        "gates": [
            {"id": "gate-c", "name": "Gate C · North-East Plaza", "short_name": "Gate C", "zone": "North Stand & East Stand", "operating_status": "Optimal", "queue_length": 42, "wait_minutes": 3, "processing_rate_per_min": 38, "open_counters": 6, "total_counters": 6, "is_accessible": True, "accessibility_detail": "Step-free turnstiles, wide mobility lane & lift nearby", "directions": "2 min walk from Metro Shuttle Bay 2", "map_x": 310, "map_y": 45, "is_recommended": True, "eligible": True},
            {"id": "gate-b", "name": "Gate B · West Concourse", "short_name": "Gate B", "zone": "West Stand & Club Terrace", "operating_status": "Moderate", "queue_length": 118, "wait_minutes": 9, "processing_rate_per_min": 28, "open_counters": 4, "total_counters": 5, "is_accessible": True, "accessibility_detail": "Step-free ramp & accessible scanner lane", "directions": "4 min walk from Lot C Parking", "map_x": 65, "map_y": 120, "is_recommended": False, "eligible": True},
            {"id": "gate-a", "name": "Gate A · South Plaza", "short_name": "Gate A", "zone": "South Stand & Family Zone", "operating_status": "Busy", "queue_length": 195, "wait_minutes": 14, "processing_rate_per_min": 32, "open_counters": 6, "total_counters": 6, "is_accessible": True, "accessibility_detail": "Step-free access & family priority lane", "directions": "3 min walk from Cubbon Metro Link", "map_x": 200, "map_y": 200, "is_recommended": False, "eligible": False},
            {"id": "gate-d", "name": "Gate D · East Courtyard", "short_name": "Gate D", "zone": "East Stand & General", "operating_status": "High Load", "queue_length": 260, "wait_minutes": 18, "processing_rate_per_min": 25, "open_counters": 5, "total_counters": 6, "is_accessible": False, "accessibility_detail": "Standard turnstiles only; stairs to upper tier", "directions": "Heavy arrival wave — try Gate C instead", "map_x": 335, "map_y": 120, "is_recommended": False, "eligible": False},
        ],
        "ticket": {"id": "tkt-90421", "pass_code": "A360-KVA-108-22", "title": "South Asian Athletics & Evening Finals", "subtitle": "Championship Evening Session", "tier": "Season Member Pass", "holder_name": "Aarav Mehta", "valid_zone": "North Stand & Concourse", "date_display": "Today · 18:00 IST", "location_meta": "Section 108 · Row 14 · Seat 22"},
        "alerts": [
            {"id": "al-st-1", "gate_id": "gate-d", "title": "Gate D Queue Threshold Exceeded", "severity": "High Load", "detail": "Wait time reached 18 mins (260 guests queued).", "timestamp_label": "17:28 IST (Demo)"},
        ],
        "vendors": [
            {"id": "v-st-1", "name": "Namma Grill", "specialty": "Smash Burgers & Masala Fries", "area": "North Concourse · Kiosk 12", "avg_prep_mins": 8, "queue_wait_mins": 26},
            {"id": "v-st-2", "name": "Terrace Spice Kitchen", "specialty": "Tikka Bowls, Wraps & Coolers", "area": "North-East Plaza · Kiosk 08", "avg_prep_mins": 6, "queue_wait_mins": 19},
            {"id": "v-st-3", "name": "Concourse Brews", "specialty": "Craft Coolers & Quick Bites", "area": "Aisle 106 · Kiosk 04", "avg_prep_mins": 3, "queue_wait_mins": 22},
        ],
        "menu_items": [
            {"id": "st-food-1", "vendor_id": "v-st-1", "name": "Chargrilled Cheddar Burger & Fries", "category": "Hot Mains", "price_inr": Decimal("360.00"), "prep_time_mins": 8, "dietary_label": "High Protein", "image_key": "food-burger-fries", "description": "Flame-grilled patty, aged cheddar, pickled red onion, toasted brioche and crispy fries."},
            {"id": "st-food-2", "vendor_id": "v-st-2", "name": "Smoked Paneer Rice Bowl & Flatbread", "category": "Bowls & Wraps", "price_inr": Decimal("310.00"), "prep_time_mins": 6, "dietary_label": "Vegetarian", "image_key": "food-bowl-wrap", "description": "Charred paneer, herbed basmati rice, grilled peppers, mint chutney, warm wrap."},
            {"id": "st-food-3", "vendor_id": "v-st-2", "name": "Herb Flatbread & Hummus Mezze", "category": "Snacks & Sides", "price_inr": Decimal("260.00"), "prep_time_mins": 5, "dietary_label": "Vegetarian", "image_key": "food-mezze-flatbread", "description": "Blistered olive-oil flatbread with creamy hummus, olives, and cherry tomatoes."},
            {"id": "st-food-4", "vendor_id": "v-st-3", "name": "Sparkling Citrus & Mint Cooler", "category": "Cold Drinks", "price_inr": Decimal("150.00"), "prep_time_mins": 2, "dietary_label": "Vegan", "image_key": "food-coolers-drinks", "description": "Chilled sparkling lime, sweet orange, and crushed garden mint over ice."},
        ],
        "locations": [
            {"id": "loc-st-1", "location_type": "seat", "type_label": "Seat", "label": "North Stand · Sec 108 · Row 14 · Seat 22", "short_label": "Sec 108 · R14 S22", "runner_note": "Delivered straight to your seat via Aisle 108", "qr_code_ref": "QR-KVA-108-14-22"},
            {"id": "loc-st-2", "location_type": "table", "type_label": "Table", "label": "Club Terrace · Table 14", "short_label": "Club Table 14", "runner_note": "North concourse outdoor terrace seating", "qr_code_ref": "QR-KVA-TBL-14"},
            {"id": "loc-st-3", "location_type": "delivery_zone", "type_label": "Delivery Zone", "label": "North Concourse · Express Pickup Zone B", "short_label": "Pickup Zone B", "runner_note": "Heated pickup cubby beside Stairwell N4", "qr_code_ref": "QR-KVA-ZONE-B"},
        ],
        "order": {"id": "SS-4821", "vendor_id": "v-st-1", "location_id": "loc-st-1", "item_id": "st-food-1", "qty": 1, "status": "on_the_way", "delivery_id": "del-kva-1", "walk_mins": 5},
        "shuttles": [
            {"id": "st-sh-1", "route_name": "Route S1 — MG Road Metro Express", "departure_window": "20:45 IST (Post-Session)", "bay": "North Shuttle Bay 2", "capacity": 48, "seats_remaining": 14, "duration_mins": 16, "status": "Available"},
            {"id": "st-sh-2", "route_name": "Route S2 — Indiranagar Park & Ride", "departure_window": "20:50 IST (Post-Session)", "bay": "West Shuttle Bay 1", "capacity": 48, "seats_remaining": 6, "duration_mins": 18, "status": "Filling Fast"},
        ],
        "parking": [
            {"id": "st-pk-c", "zone_name": "Lot C — West Terrace", "bay_label": "Bay C-44 (Covered)", "walk_note": "6 min walk to Gate C", "exit_route": "Exit via Outer Ring Feeder South", "occupancy_percent": 78, "is_sample_user_pin": True},
        ],
    },
    {
        "venue": {
            "id": "neela-lagoon",
            "slug": "neela-lagoon",
            "venue_type": "waterpark",
            "type_label": "Water Park",
            "name": "Neela Lagoon Water Park",
            "city": "Goa",
            "event_title": "Coastal Lagoon Day Session",
            "event_subtitle": "12 Slides, Wave Lagoon & Cabana Terrace · Open Daily",
            "hours_display": "Park Open 09:30 – 19:00 IST",
            "opens_at_ist": "09:30",
            "closes_at_ist": "19:00",
            "countdown_label": "Next Wave Lagoon Session",
            "time_saved_food_mins": 34,
            "time_saved_gate_mins": 14,
        },
        "visitor": {"id": "usr-nl-1", "display_name": "Ananya Nair", "role": "visitor", "membership_tier": "Family Day Pass + Cabana"},
        "runner": {"id": "run-nl-1", "display_name": "Suresh Naik"},
        "gates": [
            {"id": "wp-gate-cabana", "name": "Cabana & Family Express Gate", "short_name": "Cabana Gate", "zone": "West Lagoon & Cabana Deck", "operating_status": "Optimal", "queue_length": 14, "wait_minutes": 2, "processing_rate_per_min": 24, "open_counters": 4, "total_counters": 4, "is_accessible": True, "accessibility_detail": "Zero-threshold wide entry & buggy/wheelchair path to Cabanas", "directions": "2 min walk to Cabana 14 & Changing Village", "map_x": 65, "map_y": 160, "is_recommended": True, "eligible": True},
            {"id": "wp-entry-main", "name": "Main Oasis Wristband Gate", "short_name": "Main Gate", "zone": "General Admission & Lockers", "operating_status": "High Load", "queue_length": 145, "wait_minutes": 16, "processing_rate_per_min": 30, "open_counters": 7, "total_counters": 8, "is_accessible": True, "accessibility_detail": "Step-free plaza & accessible locker hall", "directions": "Peak coach arrival window; Cabana Gate faster for your pass", "map_x": 200, "map_y": 32, "is_recommended": False, "eligible": True},
            {"id": "wp-gate-east", "name": "East Coastal Entry", "short_name": "East Entry", "zone": "Coral Slides & Palm Beach", "operating_status": "Moderate", "queue_length": 52, "wait_minutes": 7, "processing_rate_per_min": 22, "open_counters": 3, "total_counters": 4, "is_accessible": True, "accessibility_detail": "Step-free boardwalk to Palm Beach Loungers", "directions": "Closest to Coastal Shuttle Coach Bay 1", "map_x": 335, "map_y": 110, "is_recommended": False, "eligible": False},
        ],
        "ticket": {"id": "wp-pass-1", "pass_code": "A360-NEELA-CAB14", "title": "Neela Lagoon Full-Day Wristband", "subtitle": "All Slides + Wave Lagoon + Cabana 14", "tier": "RFID Wristband + Cabana", "holder_name": "Ananya Nair", "valid_zone": "All Pools, Slides & Cabana Deck", "date_display": "Today · 09:30 – 19:00 IST", "location_meta": "Lagoon · Cabana 14 · Locker B-108"},
        "alerts": [
            {"id": "al-wp-1", "gate_id": "wp-entry-main", "title": "Main Oasis Entry Coach Surge", "severity": "High Load", "detail": "Wait reached 16 mins after coastal bus arrivals.", "timestamp_label": "11:45 IST (Demo)"},
        ],
        "vendors": [
            {"id": "v-wp-1", "name": "Tidepool Kitchen", "specialty": "Rice Bowls, Wraps & Flatbreads", "area": "Lagoon Promenade · Hut 3", "avg_prep_mins": 7, "queue_wait_mins": 32},
            {"id": "v-wp-2", "name": "CocoWave Juice Bar", "specialty": "Fresh Coolers & Acai Bowls", "area": "Palm Beach · Kiosk 1", "avg_prep_mins": 4, "queue_wait_mins": 21},
        ],
        "menu_items": [
            {"id": "wp-food-1", "vendor_id": "v-wp-1", "name": "Grilled Paneer & Mango Rice Bowl", "category": "Bowls & Wraps", "price_inr": Decimal("380.00"), "prep_time_mins": 7, "dietary_label": "Vegetarian", "image_key": "food-bowl-wrap", "description": "Spiced grilled paneer, fragrant rice, roasted peppers, and fresh mint wrap."},
            {"id": "wp-food-2", "vendor_id": "v-wp-1", "name": "Coastal Herb Flatbread & Hummus", "category": "Hot Mains", "price_inr": Decimal("340.00"), "prep_time_mins": 8, "dietary_label": "Vegetarian", "image_key": "food-mezze-flatbread", "description": "Stone-baked olive-oil flatbread with hummus, marinated olives, and feta."},
            {"id": "wp-food-3", "vendor_id": "v-wp-2", "name": "Tropical Citrus & Mint Cooler", "category": "Cold Drinks", "price_inr": Decimal("170.00"), "prep_time_mins": 3, "dietary_label": "Vegan", "image_key": "food-coolers-drinks", "description": "Chilled citrus splash with lime, mint leaves, and crushed ice."},
            {"id": "wp-food-4", "vendor_id": "v-wp-2", "name": "Berry Acai Cup & Warm Churros", "category": "Snacks & Sides", "price_inr": Decimal("260.00"), "prep_time_mins": 4, "dietary_label": "Vegetarian", "image_key": "food-churros-acai", "description": "Chilled berry acai bowl paired with crisp cinnamon-dusted churros."},
        ],
        "locations": [
            {"id": "loc-wp-1", "location_type": "cabana", "type_label": "Cabana", "label": "Lagoon Deck · Cabana 14", "short_label": "Cabana 14", "runner_note": "Shaded family cabana beside Lazy River West", "qr_code_ref": "QR-NL-CAB-14"},
            {"id": "loc-wp-2", "location_type": "lounger", "type_label": "Lounger", "label": "Palm Beach · Sun Lounger L-32", "short_label": "Lounger L-32", "runner_note": "Front-row umbrella zone facing Wave Lagoon", "qr_code_ref": "QR-NL-LNG-32"},
            {"id": "loc-wp-3", "location_type": "table", "type_label": "Table", "label": "Tidal Terrace · Shade Table T-09", "short_label": "Table T-09", "runner_note": "Dry dining deck near family lockers", "qr_code_ref": "QR-NL-TBL-09"},
            {"id": "loc-wp-4", "location_type": "delivery_zone", "type_label": "Delivery Zone", "label": "Splash Cove · Waterproof Locker Drop B", "short_label": "Locker Drop B", "runner_note": "Insulated drop cubby beside towel kiosk", "qr_code_ref": "QR-NL-ZONE-B"},
        ],
        "order": {"id": "SS-7109", "vendor_id": "v-wp-1", "location_id": "loc-wp-1", "item_id": "wp-food-1", "qty": 2, "status": "on_the_way", "delivery_id": "del-nl-1", "walk_mins": 4},
        "shuttles": [
            {"id": "wp-sh-1", "route_name": "Coastal Loop A — Calangute & Candolim", "departure_window": "17:30 IST · Every 20 mins", "bay": "Oasis Coach Bay 1", "capacity": 40, "seats_remaining": 19, "duration_mins": 14, "status": "Available"},
        ],
        "parking": [
            {"id": "wp-pk-2", "zone_name": "Palm Lot P2 — Shaded Family Bays", "bay_label": "Row G · Bay 18", "walk_note": "4 min walk to Cabana Express Gate", "exit_route": "Exit via Coastal Road Eastbound", "occupancy_percent": 71, "is_sample_user_pin": True},
        ],
    },
    {
        "venue": {
            "id": "aravalli-park",
            "slug": "aravalli-park",
            "venue_type": "amusement_park",
            "type_label": "Amusement Park",
            "name": "Aravalli Adventure Park",
            "city": "Pune",
            "event_title": "Autumn Coaster & Lights Weekend",
            "event_subtitle": "28 Rides, Family Midway & Evening Lantern Parade",
            "hours_display": "Park Open 10:00 – 21:00 IST",
            "opens_at_ist": "10:00",
            "closes_at_ist": "21:00",
            "countdown_label": "Lantern Parade Starts",
            "time_saved_food_mins": 24,
            "time_saved_gate_mins": 12,
        },
        "visitor": {"id": "usr-ap-1", "display_name": "Rohan Kulkarni", "role": "visitor", "membership_tier": "Weekend Explorer Pass"},
        "runner": {"id": "run-ap-1", "display_name": "Vikram Deshmukh"},
        "gates": [
            {"id": "ap-gate-east", "name": "East Woodland Entry", "short_name": "East Gate", "zone": "Coaster Plaza & Pine Lot B", "operating_status": "Optimal", "queue_length": 28, "wait_minutes": 4, "processing_rate_per_min": 26, "open_counters": 4, "total_counters": 4, "is_accessible": False, "accessibility_detail": "Gravel path; North Timber Gate is paved step-free", "directions": "Shortest wait · 3 min walk from Pine Lot B", "map_x": 330, "map_y": 115, "is_recommended": True, "eligible": True},
            {"id": "ap-gate-north", "name": "North Timber Gate", "short_name": "North Gate", "zone": "Main Plaza & Accessible Entry", "operating_status": "Moderate", "queue_length": 48, "wait_minutes": 6, "processing_rate_per_min": 30, "open_counters": 6, "total_counters": 6, "is_accessible": True, "accessibility_detail": "Paved step-free plaza, stroller & mobility priority lane", "directions": "Best step-free & stroller entrance", "map_x": 200, "map_y": 32, "is_recommended": False, "eligible": True},
            {"id": "ap-gate-south", "name": "Main South Coach Gate", "short_name": "South Gate", "zone": "Group Arrivals", "operating_status": "High Load", "queue_length": 175, "wait_minutes": 16, "processing_rate_per_min": 28, "open_counters": 5, "total_counters": 6, "is_accessible": True, "accessibility_detail": "Step-free access", "directions": "Heavy tour bus arrivals; try East Woodland Entry", "map_x": 200, "map_y": 200, "is_recommended": False, "eligible": False},
        ],
        "ticket": {"id": "ap-pass-1", "pass_code": "A360-ARV-EXP-02", "title": "Aravalli Explorer Day Pass", "subtitle": "Full Park Access + Lantern Parade", "tier": "Weekend Explorer Pass", "holder_name": "Rohan Kulkarni", "valid_zone": "Full Park + Amphitheatre", "date_display": "Today · 10:00 – 21:00 IST", "location_meta": "Day Tier · All Zones · Group 2"},
        "alerts": [
            {"id": "al-ap-1", "gate_id": "ap-gate-south", "title": "South Coach Gate Congestion", "severity": "High Load", "detail": "175 guests queued after tour coach arrivals.", "timestamp_label": "10:50 IST (Demo)"},
        ],
        "vendors": [
            {"id": "v-ap-1", "name": "Timberline Smokehouse", "specialty": "Grilled Burgers & Loaded Fries", "area": "Main Plaza · Lodge 2", "avg_prep_mins": 8, "queue_wait_mins": 24},
            {"id": "v-ap-2", "name": "Midway Kettle & Sweets", "specialty": "Churros, Acai & Coolers", "area": "Carousel Walk · Stand 5", "avg_prep_mins": 4, "queue_wait_mins": 19},
        ],
        "menu_items": [
            {"id": "ap-food-1", "vendor_id": "v-ap-1", "name": "Smoked Cheddar Burger & Fries", "category": "Hot Mains", "price_inr": Decimal("350.00"), "prep_time_mins": 8, "dietary_label": "High Protein", "image_key": "food-burger-fries", "description": "Flame-seared patty, melted cheddar, toasted bun, and seasoned fries."},
            {"id": "ap-food-2", "vendor_id": "v-ap-2", "name": "Warm Cinnamon Churros & Berry Cup", "category": "Snacks & Sides", "price_inr": Decimal("240.00"), "prep_time_mins": 4, "dietary_label": "Vegetarian", "image_key": "food-churros-acai", "description": "Crisp cinnamon-sugar churros with dark chocolate dip and fresh berry cup."},
            {"id": "ap-food-3", "vendor_id": "v-ap-2", "name": "Sparkling Citrus Mint Cooler", "category": "Cold Drinks", "price_inr": Decimal("140.00"), "prep_time_mins": 2, "dietary_label": "Vegan", "image_key": "food-coolers-drinks", "description": "Chilled sparkling citrus refresher with garden mint."},
        ],
        "locations": [
            {"id": "loc-ap-1", "location_type": "table", "type_label": "Table", "label": "Main Plaza · Picnic Table P-08", "short_label": "Table P-08", "runner_note": "Central courtyard beside Carousel", "qr_code_ref": "QR-ARV-TBL-08"},
            {"id": "loc-ap-2", "location_type": "seat", "type_label": "Seat", "label": "Amphitheatre · Row C · Seat 12", "short_label": "Stage Row C S12", "runner_note": "Parade viewing stand seating", "qr_code_ref": "QR-ARV-ST-C12"},
            {"id": "loc-ap-3", "location_type": "delivery_zone", "type_label": "Delivery Zone", "label": "Coaster Plaza · Pickup Zone A", "short_label": "Coaster Zone A", "runner_note": "Locker shelf next to Summit Coaster exit", "qr_code_ref": "QR-ARV-ZONE-A"},
        ],
        "order": {"id": "SS-3318", "vendor_id": "v-ap-1", "location_id": "loc-ap-1", "item_id": "ap-food-1", "qty": 1, "status": "ready", "delivery_id": "del-ap-1", "walk_mins": 3},
        "shuttles": [
            {"id": "ap-sh-1", "route_name": "Hills Express — Pune Station Link", "departure_window": "20:30 IST · Post-Parade", "bay": "Timber Coach Bay 2", "capacity": 48, "seats_remaining": 22, "duration_mins": 22, "status": "Available"},
        ],
        "parking": [
            {"id": "ap-pk-b", "zone_name": "Pine Lot B — Main Family Parking", "bay_label": "Zone 4 · Space 82", "walk_note": "3 min walk to East Woodland Entry", "exit_route": "Exit via Expressway Link North", "occupancy_percent": 69, "is_sample_user_pin": True},
        ],
    },
    {
        "venue": {
            "id": "bayview-resort",
            "slug": "bayview-resort",
            "venue_type": "resort",
            "type_label": "Resort",
            "name": "Bayview Coastal Resort",
            "city": "Kovalam",
            "event_title": "Weekend Wellness & Beach Club",
            "event_subtitle": "Infinity Pool, Spa Pavilion & Private Cove",
            "hours_display": "Resort Grounds 07:00 – 22:30 IST",
            "opens_at_ist": "07:00",
            "closes_at_ist": "22:30",
            "countdown_label": "Sunset Terrace Music",
            "time_saved_food_mins": 22,
            "time_saved_gate_mins": 10,
        },
        "visitor": {"id": "usr-rs-1", "display_name": "Meera Krishnan", "role": "visitor", "membership_tier": "Ocean Suite Guest"},
        "runner": {"id": "run-rs-1", "display_name": "Arjun Menon"},
        "gates": [
            {"id": "rs-gate-beach", "name": "South Cove Pavilion Gate", "short_name": "Cove Gate", "zone": "Infinity Pool & Beach Cabanas", "operating_status": "Optimal", "queue_length": 10, "wait_minutes": 2, "processing_rate_per_min": 20, "open_counters": 3, "total_counters": 3, "is_accessible": True, "accessibility_detail": "Boardwalk ramp directly to pool terrace", "directions": "Fastest entry for digital resort pass holders", "map_x": 330, "map_y": 120, "is_recommended": True, "eligible": True},
            {"id": "rs-gate-lobby", "name": "Main Lobby Check-In", "short_name": "Main Lobby", "zone": "Valet & Suite Desk", "operating_status": "Busy", "queue_length": 44, "wait_minutes": 12, "processing_rate_per_min": 12, "open_counters": 4, "total_counters": 5, "is_accessible": True, "accessibility_detail": "Step-free valet drop & lift access", "directions": "Peak afternoon arrival check-in", "map_x": 70, "map_y": 120, "is_recommended": False, "eligible": True},
        ],
        "ticket": {"id": "rs-pass-1", "pass_code": "A360-BAY-R18", "title": "Bayview Ocean Suite Digital Key", "subtitle": "Pool, Cove & Sunset Terrace Access", "tier": "Ocean Suite Guest", "holder_name": "Meera Krishnan", "valid_zone": "Infinity Pool, Beach Cove & Spa", "date_display": "Active Stay · Today", "location_meta": "Suite 304 · Pool Deck · Spot R-18"},
        "alerts": [
            {"id": "al-rs-1", "gate_id": "rs-gate-lobby", "title": "Lobby Check-In Afternoon Peak", "severity": "Rising Queue", "detail": "Wait time at 12 mins during 15:00 IST check-in window.", "timestamp_label": "15:10 IST (Demo)"},
        ],
        "vendors": [
            {"id": "v-rs-1", "name": "Veranda Coastal Kitchen", "specialty": "Mezze Flatbreads & Bowls", "area": "Pool Terrace · Bar 1", "avg_prep_mins": 7, "queue_wait_mins": 22},
            {"id": "v-rs-2", "name": "Cove Espresso & Juices", "specialty": "Fresh Coolers & Sweets", "area": "Spa Courtyard · Kiosk 2", "avg_prep_mins": 4, "queue_wait_mins": 16},
        ],
        "menu_items": [
            {"id": "rs-food-1", "vendor_id": "v-rs-1", "name": "Coastal Mezze & Blistered Flatbread", "category": "Bowls & Wraps", "price_inr": Decimal("420.00"), "prep_time_mins": 7, "dietary_label": "Vegetarian", "image_key": "food-mezze-flatbread", "description": "Whipped feta, roasted olives, hummus, and warm rosemary flatbread."},
            {"id": "rs-food-2", "vendor_id": "v-rs-2", "name": "Chilled Citrus & Mint Cooler", "category": "Cold Drinks", "price_inr": Decimal("180.00"), "prep_time_mins": 3, "dietary_label": "Vegan", "image_key": "food-coolers-drinks", "description": "Freshly pressed citrus juice with garden mint over crushed ice."},
        ],
        "locations": [
            {"id": "loc-rs-1", "location_type": "lounger", "type_label": "Lounger", "label": "Infinity Terrace · Pool Lounger R-18", "short_label": "Lounger R-18", "runner_note": "Upper salt-pool sun deck", "qr_code_ref": "QR-BAY-LNG-18"},
            {"id": "loc-rs-2", "location_type": "cabana", "type_label": "Cabana", "label": "Cove Beachfront · Cabana 06", "short_label": "Beach Cabana 06", "runner_note": "Private cove boardwalk", "qr_code_ref": "QR-BAY-CAB-06"},
            {"id": "loc-rs-3", "location_type": "table", "type_label": "Table", "label": "Harbor Veranda · Table V-04", "short_label": "Veranda Table V-04", "runner_note": "Shaded coastal dining terrace", "qr_code_ref": "QR-BAY-TBL-04"},
        ],
        "order": {"id": "SS-6204", "vendor_id": "v-rs-1", "location_id": "loc-rs-1", "item_id": "rs-food-1", "qty": 1, "status": "on_the_way", "delivery_id": "del-rs-1", "walk_mins": 3},
        "shuttles": [
            {"id": "rs-sh-1", "route_name": "Kovalam Lighthouse Electric Shuttle", "departure_window": "19:00 IST · Every 30 mins", "bay": "Marina Portico", "capacity": 16, "seats_remaining": 11, "duration_mins": 10, "status": "Available"},
        ],
        "parking": [
            {"id": "rs-pk-1", "zone_name": "Marina Valet Deck", "bay_label": "Bay M-12 (EV Ready)", "walk_note": "2 min walk to Main Lobby", "exit_route": "Exit via Lighthouse Cliff Road", "occupancy_percent": 66, "is_sample_user_pin": True},
        ],
    },
    {
        "venue": {
            "id": "deccan-pavilion",
            "slug": "deccan-pavilion",
            "venue_type": "event_venue",
            "type_label": "Event Venue",
            "name": "Deccan Live Pavilion",
            "city": "Hyderabad",
            "event_title": "Electronic Symphony Live Tour",
            "event_subtitle": "Indoor Arena & Mezzanine Lounge · 18,500 capacity",
            "hours_display": "Doors 18:00 · Main Set 20:30 IST",
            "opens_at_ist": "18:00",
            "closes_at_ist": "23:30",
            "countdown_label": "Headline Set Starts",
            "time_saved_food_mins": 26,
            "time_saved_gate_mins": 14,
        },
        "visitor": {"id": "usr-ev-1", "display_name": "Zara Siddiqui", "role": "visitor", "membership_tier": "Mezzanine Lounge Pass"},
        "runner": {"id": "run-ev-1", "display_name": "Imran Shaik"},
        "gates": [
            {"id": "ev-door-east", "name": "East Mezzanine Door", "short_name": "East Door", "zone": "Mezzanine & Accessible Lift", "operating_status": "Optimal", "queue_length": 22, "wait_minutes": 3, "processing_rate_per_min": 26, "open_counters": 4, "total_counters": 4, "is_accessible": True, "accessibility_detail": "Direct step-free lift to Mezzanine Boxes & Floor", "directions": "2 min walk from Atrium Multi-Storey Level 2", "map_x": 330, "map_y": 115, "is_recommended": True, "eligible": True},
            {"id": "ev-door-main", "name": "Main Atrium Doors", "short_name": "Main Atrium", "zone": "General Standing & Lower Tier", "operating_status": "High Load", "queue_length": 210, "wait_minutes": 17, "processing_rate_per_min": 30, "open_counters": 6, "total_counters": 7, "is_accessible": True, "accessibility_detail": "Step-free foyer", "directions": "Heavy pre-show queue; try East Mezzanine Door", "map_x": 200, "map_y": 200, "is_recommended": False, "eligible": False},
        ],
        "ticket": {"id": "ev-pass-1", "pass_code": "A360-DEC-B4-07", "title": "Electronic Symphony Live Tour", "subtitle": "Mezzanine Lounge & Box Seating", "tier": "Mezzanine Lounge Pass", "holder_name": "Zara Siddiqui", "valid_zone": "Mezzanine & Main Hall", "date_display": "Tonight · 20:30 IST", "location_meta": "Mezzanine · Box 04 · Seat 07"},
        "alerts": [
            {"id": "al-ev-1", "gate_id": "ev-door-main", "title": "Main Atrium Doors Pre-Show Surge", "severity": "High Load", "detail": "210 guests queued; 17 min wait.", "timestamp_label": "19:18 IST (Demo)"},
        ],
        "vendors": [
            {"id": "v-ev-1", "name": "Foyer Bao & Dimsum", "specialty": "Steamed Bao & Crispy Bites", "area": "West Foyer · Counter 3", "avg_prep_mins": 6, "queue_wait_mins": 25},
            {"id": "v-ev-2", "name": "Atrium Botanical Bar", "specialty": "Zero-Proof Coolers & Spritzers", "area": "Mezzanine Bar · East", "avg_prep_mins": 3, "queue_wait_mins": 28},
        ],
        "menu_items": [
            {"id": "ev-food-1", "vendor_id": "v-ev-1", "name": "Crispy Sesame Tofu Bao (2 pcs)", "category": "Hot Mains", "price_inr": Decimal("310.00"), "prep_time_mins": 6, "dietary_label": "Vegan", "image_key": "food-bao-buns", "description": "Fluffy steamed bao buns stuffed with crispy sesame tofu and cucumber ribbons."},
            {"id": "ev-food-2", "vendor_id": "v-ev-2", "name": "Sparkling Citrus & Mint Cooler", "category": "Cold Drinks", "price_inr": Decimal("195.00"), "prep_time_mins": 2, "dietary_label": "Vegan", "image_key": "food-coolers-drinks", "description": "Sparkling blood orange, lime, and crushed mint over ice."},
        ],
        "locations": [
            {"id": "loc-ev-1", "location_type": "seat", "type_label": "Seat", "label": "Mezzanine Tier · Box 4 · Seat 07", "short_label": "Box 4 · Seat 07", "runner_note": "East mezzanine hospitality corridor", "qr_code_ref": "QR-DEC-B4-07"},
            {"id": "loc-ev-2", "location_type": "table", "type_label": "Table", "label": "Atrium Lounge · Table L-11", "short_label": "Lounge Table L-11", "runner_note": "Pre-show acoustic lounge area", "qr_code_ref": "QR-DEC-TBL-11"},
            {"id": "loc-ev-3", "location_type": "delivery_zone", "type_label": "Delivery Zone", "label": "West Foyer · Express Shelf A", "short_label": "Foyer Shelf A", "runner_note": "Heated pickup cubby beside Door 2", "qr_code_ref": "QR-DEC-ZONE-A"},
        ],
        "order": {"id": "SS-8902", "vendor_id": "v-ev-1", "location_id": "loc-ev-1", "item_id": "ev-food-1", "qty": 1, "status": "on_the_way", "delivery_id": "del-ev-1", "walk_mins": 4},
        "shuttles": [
            {"id": "ev-sh-1", "route_name": "HITEC City Night Link Shuttle", "departure_window": "22:45 IST (Post-Show)", "bay": "Pavilion West Curb", "capacity": 45, "seats_remaining": 17, "duration_mins": 14, "status": "Available"},
        ],
        "parking": [
            {"id": "ev-pk-1", "zone_name": "Atrium Multi-Storey", "bay_label": "Level 2 · Bay 34", "walk_note": "2 min covered bridge to East Mezzanine Door", "exit_route": "Exit via Jubilee Ring Road", "occupancy_percent": 81, "is_sample_user_pin": True},
        ],
    },
]


_DEMO_HASH_CACHE: dict[str, str] = {}


def _resolve_demo_password_hash(explicit_password: str | None = None) -> str | None:
    settings = get_settings()
    if settings.environment.lower() not in LOCAL_DEV_ENVIRONMENTS:
        return None
    raw = explicit_password or settings.demo_account_password or ""
    if not raw.strip():
        raw = secrets.token_urlsafe(16)
    if raw not in _DEMO_HASH_CACHE:
        _DEMO_HASH_CACHE[raw] = hash_password(raw)
    return _DEMO_HASH_CACHE[raw]


def seed_database(db: Session, demo_password: str | None = None) -> dict[str, int]:
    counts = {"venues": 0, "gates": 0, "vendors": 0, "menu_items": 0, "locations": 0}
    demo_pw_hash = _resolve_demo_password_hash(demo_password)

    for entry in SEED_VENUES:
        v_data = entry["venue"]
        venue_id = v_data["id"]
        venue_short = venue_id.split("-")[0]

        db.merge(Venue(**v_data, is_demo=True))
        db.flush()
        counts["venues"] += 1

        visitor = entry["visitor"]
        visitor_email = f"visitor.{venue_short}@arena360.demo"
        db.merge(
            User(
                id=visitor["id"],
                venue_id=venue_id,
                email=visitor_email,
                password_hash=demo_pw_hash,
                display_name=visitor["display_name"],
                role="visitor",
                membership_tier=visitor["membership_tier"],
                is_active=True,
                is_demo=True,
            )
        )

        # Development-only role accounts for admin, gate_staff, runner, and vendors
        if demo_pw_hash:
            db.merge(
                User(
                    id=f"adm-{venue_short}-1",
                    venue_id=venue_id,
                    email=f"admin.{venue_short}@arena360.demo",
                    password_hash=demo_pw_hash,
                    display_name=f"{v_data['name']} Admin",
                    role="admin",
                    membership_tier="Operations Admin",
                    is_active=True,
                    is_demo=True,
                )
            )
            db.merge(
                User(
                    id=f"stf-{venue_short}-1",
                    venue_id=venue_id,
                    email=f"staff.{venue_short}@arena360.demo",
                    password_hash=demo_pw_hash,
                    display_name=f"{v_data['name']} Gate Staff",
                    role="gate_staff",
                    membership_tier="Gate Operations",
                    is_active=True,
                    is_demo=True,
                )
            )

        runner = entry["runner"]
        db.merge(DeliveryRunner(id=runner["id"], venue_id=venue_id, display_name=runner["display_name"], status="delivering", is_demo=True))
        if demo_pw_hash:
            db.merge(
                User(
                    id=f"usr-{runner['id']}",
                    venue_id=venue_id,
                    email=f"runner.{venue_short}@arena360.demo",
                    password_hash=demo_pw_hash,
                    display_name=runner["display_name"],
                    role="runner",
                    runner_id=runner["id"],
                    membership_tier="Delivery Runner",
                    is_active=True,
                    is_demo=True,
                )
            )
        db.flush()

        now_utc = datetime.now(timezone.utc)
        for g in entry["gates"]:
            open_cnt = max(0, int(g["open_counters"]))
            total_rate = float(g["processing_rate_per_min"])
            per_counter_rate = round(total_rate / open_cnt, 2) if open_cnt > 0 else 6.0
            base_arrival = round(total_rate * (1.18 if g["operating_status"] in ("High Load", "Busy") else 0.72), 2)
            queue_cap = max(120, int(g["queue_length"]) + 100) if g["operating_status"] == "High Load" else 280
            db.merge(
                EntranceGate(
                    id=g["id"],
                    venue_id=venue_id,
                    name=g["name"],
                    short_name=g["short_name"],
                    zone=g["zone"],
                    operating_status=g["operating_status"],
                    queue_length=g["queue_length"],
                    wait_minutes=g["wait_minutes"],
                    processing_rate_per_min=g["processing_rate_per_min"],
                    processing_rate_per_counter=per_counter_rate,
                    estimated_arrival_rate=base_arrival,
                    queue_capacity=queue_cap,
                    walk_time_mins=2 if g.get("is_recommended") else 4,
                    open_counters=g["open_counters"],
                    total_counters=g["total_counters"],
                    is_accessible=g["is_accessible"],
                    accessibility_detail=g["accessibility_detail"],
                    directions=g["directions"],
                    map_x=g["map_x"],
                    map_y=g["map_y"],
                    is_recommended=g["is_recommended"],
                    telemetry_source="simulated_demo",
                    last_telemetry_at=now_utc,
                    is_demo=True,
                )
            )
            counts["gates"] += 1
        db.flush()

        t = entry["ticket"]
        existing_ticket = db.scalar(select(Ticket).where(Ticket.id == t["id"]))
        qr_token = (
            existing_ticket.qr_token
            if existing_ticket and existing_ticket.qr_token
            else generate_opaque_token(24)
        )
        entry_status = existing_ticket.entry_status if existing_ticket else "unused"
        db.merge(
            Ticket(
                id=t["id"],
                venue_id=venue_id,
                user_id=visitor["id"],
                pass_code=t["pass_code"],
                qr_token=qr_token,
                title=t["title"],
                subtitle=t["subtitle"],
                tier=t["tier"],
                holder_name=t["holder_name"],
                valid_zone=t["valid_zone"],
                date_display=t["date_display"],
                location_meta=t["location_meta"],
                status="Sample Pass",
                requires_accessible=False,
                valid_from=now_utc - timedelta(hours=2),
                valid_until=now_utc + timedelta(hours=16),
                entry_status=entry_status,
                is_demo=True,
            )
        )
        db.flush()

        for g in entry["gates"]:
            existing_elig = db.scalar(
                select(TicketGateEligibility).where(
                    TicketGateEligibility.ticket_id == t["id"],
                    TicketGateEligibility.gate_id == g["id"],
                )
            )
            if existing_elig is None:
                db.add(
                    TicketGateEligibility(
                        venue_id=venue_id,
                        ticket_id=t["id"],
                        gate_id=g["id"],
                        is_eligible=g["eligible"],
                    )
                )
            else:
                existing_elig.is_eligible = g["eligible"]

            existing_snap = db.scalar(
                select(GateQueueSnapshot).where(
                    GateQueueSnapshot.venue_id == venue_id,
                    GateQueueSnapshot.gate_id == g["id"],
                    GateQueueSnapshot.recorded_at == DEMO_TIMESTAMP,
                )
            )
            if existing_snap is None:
                open_cnt = max(0, int(g["open_counters"]))
                total_rate = float(g["processing_rate_per_min"])
                base_arrival = round(total_rate * (1.18 if g["operating_status"] in ("High Load", "Busy") else 0.72), 2)
                db.add(
                    GateQueueSnapshot(
                        venue_id=venue_id,
                        gate_id=g["id"],
                        queue_length=g["queue_length"],
                        estimated_wait_minutes=g["wait_minutes"],
                        processing_rate_per_min=g["processing_rate_per_min"],
                        arrival_rate_per_min=base_arrival,
                        active_counters=open_cnt,
                        telemetry_source="simulated_demo",
                        recorded_at=DEMO_TIMESTAMP,
                        is_demo=True,
                    )
                )

        for al in entry["alerts"]:
            alert_type = "critical_congestion" if al["severity"] == "High Load" else "rising_trend"
            dedup_key = f"{venue_id}:{al['gate_id']}:{alert_type}" if al.get("gate_id") else None
            db.merge(
                CongestionAlert(
                    id=al["id"],
                    venue_id=venue_id,
                    gate_id=al["gate_id"],
                    alert_type=alert_type,
                    dedup_key=dedup_key,
                    title=al["title"],
                    severity=al["severity"],
                    detail=al["detail"],
                    timestamp_label=al["timestamp_label"],
                    is_active=True,
                    is_acknowledged=False,
                    is_demo=True,
                )
            )

        for vn in entry["vendors"]:
            db.merge(
                Vendor(
                    id=vn["id"],
                    venue_id=venue_id,
                    name=vn["name"],
                    specialty=vn["specialty"],
                    area=vn["area"],
                    avg_prep_mins=vn["avg_prep_mins"],
                    queue_wait_mins=vn["queue_wait_mins"],
                    is_open=True,
                    is_demo=True,
                )
            )
            if demo_pw_hash:
                db.merge(
                    User(
                        id=f"usr-{vn['id']}",
                        venue_id=venue_id,
                        email=f"vendor.{vn['id']}@arena360.demo",
                        password_hash=demo_pw_hash,
                        display_name=f"{vn['name']} Kitchen",
                        role="vendor",
                        vendor_id=vn["id"],
                        membership_tier="Vendor Staff",
                        is_active=True,
                        is_demo=True,
                    )
                )
            counts["vendors"] += 1
        db.flush()

        item_prices: dict[str, Decimal] = {}
        for item in entry["menu_items"]:
            item_prices[item["id"]] = item["price_inr"]
            db.merge(
                MenuItem(
                    id=item["id"],
                    venue_id=venue_id,
                    vendor_id=item["vendor_id"],
                    name=item["name"],
                    category=item["category"],
                    price_inr=item["price_inr"],
                    prep_time_mins=item["prep_time_mins"],
                    dietary_label=item["dietary_label"],
                    image_key=item["image_key"],
                    description=item["description"],
                    is_available=True,
                    is_demo=True,
                )
            )
            counts["menu_items"] += 1

        for loc in entry["locations"]:
            db.merge(
                DeliveryLocation(
                    id=loc["id"],
                    venue_id=venue_id,
                    location_type=loc["location_type"],
                    type_label=loc["type_label"],
                    label=loc["label"],
                    short_label=loc["short_label"],
                    runner_note=loc["runner_note"],
                    qr_code_ref=loc["qr_code_ref"],
                    is_active=True,
                    is_demo=True,
                )
            )
            counts["locations"] += 1

        db.flush()

        ord_data = entry["order"]
        unit_price = item_prices[ord_data["item_id"]]
        total_inr = unit_price * ord_data["qty"]
        db.merge(
            FoodOrder(
                id=ord_data["id"],
                order_reference=ord_data["id"],
                venue_id=venue_id,
                user_id=visitor["id"],
                vendor_id=ord_data["vendor_id"],
                delivery_location_id=ord_data["location_id"],
                delivery_mode="immediate",
                scheduled_for_label="Now",
                status=ord_data["status"],
                total_inr=total_inr,
                customer_note="Sample demonstration order",
                is_demo=True,
            )
        )
        db.flush()

        existing_oi = db.scalar(
            select(OrderItem).where(
                OrderItem.order_id == ord_data["id"],
                OrderItem.menu_item_id == ord_data["item_id"],
            )
        )
        if existing_oi is None:
            db.add(
                OrderItem(
                    venue_id=venue_id,
                    order_id=ord_data["id"],
                    menu_item_id=ord_data["item_id"],
                    quantity=ord_data["qty"],
                    unit_price_inr=unit_price,
                )
            )

        db.merge(
            Delivery(
                id=ord_data["delivery_id"],
                venue_id=venue_id,
                order_id=ord_data["id"],
                runner_id=runner["id"],
                estimated_walk_mins=ord_data["walk_mins"],
                status="en_route" if ord_data["status"] == "on_the_way" else "ready_for_pickup",
                assigned_at=DEMO_TIMESTAMP,
                is_demo=True,
            )
        )

        for idx, sh in enumerate(entry["shuttles"]):
            db.merge(
                Shuttle(
                    id=sh["id"],
                    venue_id=venue_id,
                    route_name=sh["route_name"],
                    departure_window=sh["departure_window"],
                    bay=sh["bay"],
                    capacity=sh["capacity"],
                    seats_remaining=sh["seats_remaining"],
                    duration_mins=sh["duration_mins"],
                    status=sh["status"],
                    is_demo=True,
                )
            )
            if idx == 0:
                db.flush()
                db.merge(
                    ShuttleReservation(
                        id=f"res-{sh['id']}",
                        venue_id=venue_id,
                        shuttle_id=sh["id"],
                        user_id=visitor["id"],
                        seats_reserved=1,
                        status="Sample Hold",
                        is_demo=True,
                    )
                )

        for pk in entry["parking"]:
            db.merge(
                ParkingLocation(
                    id=pk["id"],
                    venue_id=venue_id,
                    zone_name=pk["zone_name"],
                    bay_label=pk["bay_label"],
                    walk_note=pk["walk_note"],
                    exit_route=pk["exit_route"],
                    occupancy_percent=pk["occupancy_percent"],
                    is_sample_user_pin=pk["is_sample_user_pin"],
                    is_demo=True,
                )
            )

    db.commit()
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed ARENA360 demonstration data.")
    parser.add_argument(
        "--target",
        choices=["development", "production", "default"],
        default="development",
        help="Target database branch (defaults to development).",
    )
    args = parser.parse_args()

    if args.target == "default":
        with SessionLocal() as session:
            summary = seed_database(session)
            print("Target branch: default | Seeded demonstration records:", summary)
    else:
        pooled_url, _ = get_settings().get_target_urls(args.target)
        target_engine = build_engine(pooled_url)
        TargetSessionLocal = sessionmaker(
            bind=target_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        try:
            with TargetSessionLocal() as session:
                summary = seed_database(session)
                print(f"Target branch: {args.target} | Seeded demonstration records:", summary)
        finally:
            target_engine.dispose()
