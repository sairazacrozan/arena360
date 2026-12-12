# ARENA360

**Spend less time in queues and more time enjoying your day.**

ARENA360 is a universal, human-centered venue companion and operational intelligence platform designed for stadiums, water parks, amusement parks, resorts, and event venues.

## Core Product Pillars

1. **SeatServe** — Intelligent seat and location-based food delivery (supporting seats, tables, cabanas, loungers, and delivery zones, with immediate or scheduled delivery and estimated queue-time savings).
2. **GateFlow** — Intelligent entry gate congestion control (live entrance queue monitoring, estimated wait times, smart eligible gate recommendations, dynamic visitor redistribution, congestion prediction, digital ticket validation, accessible entrance recommendations, interactive schematic venue maps, and staff/counter allocation guidance).

## Current Scope: Milestone 1 — Responsive Frontend Foundation

Milestone 1 delivers the multi-venue UI shell backed by simulated demonstration data (`frontend/src/data/venuesConfig.js`) across five venue types:
- **Northgate Arena** (Stadium)
- **Solara Lagoon Water Park** (Water Park)
- **Cedarwood Adventure Park** (Amusement Park)
- **Harborview Coastal Resort** (Resort)
- **Meridian Live Pavilion** (Event Venue)

Congestion prediction algorithms, database integration, authentication, WebSockets, and agentic workflows are intentionally reserved for Milestone 2+.

### Implemented Interfaces
- **Home (`/`)**: Dual-pillar hero with **"Order food"** and **"Find the quickest entrance"**, venue selector, SeatServe delivery spot & timing controls, GateFlow smart entrance summary, combined time-saved indicator, order tracking preview, and Arena Buddy entry.
- **SeatServe (`/food`, `/seatserve`)**: Vendor menus, category filtering, delivery spot & schedule selection, persistent preview cart, and order tracking preview.
- **GateFlow (`/gates`)**: Interactive SVG venue map, live entrance queue cards, pass-eligibility & accessible entrance filters, dynamic redistribution notice, 60-minute congestion prediction chart (Recharts), and digital ticket validation preview.
- **Arena Buddy (`/buddy`)**: Personal experience assistant preview for food, entry queues, activities, and transit.
- **Supporting Pages**: Digital passes (`/tickets`), shuttle reservations & parking pin (`/shuttle-parking`).
- **Operational UI Shells (Demo Role Switch)**:
  - **Venue Admin (`/admin`)**: GateFlow congestion alerts, monitored entrances, staff & counter allocation recommendations, SeatServe active orders & runner dispatches, and arrival curve chart.
  - **Food Vendor (`/vendor`)**: Kitchen prep board across immediate and scheduled orders.
  - **Delivery Runner (`/runner`)**: Dispatch queue across seats, tables, cabanas, loungers, and delivery zones.

## Running & Verifying Locally

```bash
cd frontend
npm install
npm run dev
```

```bash
cd frontend
npm run lint
npm run build
```
