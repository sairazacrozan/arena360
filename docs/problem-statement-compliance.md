# Problem Statement Compliance Matrix (Hackathon Project Brief #26)

> **Scope**: Project Brief #26 — *Stadium Entry Gate Queue, Seat Food Delivery & Shuttle App*  
> **Platform**: ARENA360 — Universal Human-Centered Venue Companion (*Enjoy more. Wait less.*)

---

## 1. Classification Legend

- **Implemented**: Fully built end-to-end across React UI, FastAPI backend, PostgreSQL/Redis/MongoDB, and automated tests.
- **Implemented with simulated data**: Real persistent workflows and algorithms backed by Neon PostgreSQL, clearly using synthetic hackathon venue catalogs, queue telemetry, parking occupancy, or demonstration passes/payments.
- **Functional equivalent**: Meets the architectural and user-facing objective using a cohesive pattern better suited to a rapid two-day build rather than separate heavy infrastructure.
- **Partially implemented**: Core foundation exists with documented boundaries.
- **Proposed architecture**: Documented blueprint for enterprise/on-premise rollout; intentionally not deployed as an external runtime service.

---

## 2. Requirement-by-Requirement Compliance Matrix

| Brief #26 Requirement | Status | Actual ARENA360 Implementation | Honest Notes & Boundaries |
| :--- | :--- | :--- | :--- |
| **Modular Frontend Architecture** | **Functional equivalent** | Single-build **React + Vite + Tailwind CSS** SPA cleanly organized into modular `components/`, `layouts/`, `pages/`, `hooks/`, `services/`, `utils/`, and `data/`. | Not deployed as separate Module Federation micro-frontends; modular code-splitting delivers role-scoped workspaces (`/gates`, `/food`, `/shuttle-parking`, `/tickets`, `/buddy`, `/vendor`, `/runner`, `/gate-validation`, `/admin`). |
| **Smart Entrance & Queue Management (GateFlow)** | **Implemented with simulated data** | Deterministic processing-capacity estimation, 5/15/30-min linear queue forecasting, pass-eligible & step-free recommendation engine, bounded redistribution allocations (`GateRedistributionAllocation`), stale-data (`>15 min`) filtering, and 60s background telemetry worker. | Uses deterministic mathematical forecasting and synthetic queue telemetry snapshots rather than physical turnstile sensors or trained ML models. |
| **Pre-Entry Security & Bag-Rule Guide** | **Implemented with simulated data** | Venue-specific permitted/prohibited items, bag size guidance, clear-bag indicators, screening steps, ticket readiness, and `localStorage` per-venue interactive checklists across Home and Entrances pages, plus Arena Buddy Q&A integration. | Policies are clearly labeled demonstration rules for fictional venues, not official real-world venue legal rulebooks. |
| **Digital Tickets, QR Validation & Anti-Abuse** | **Implemented** | Argon2id + JWT auth, HttpOnly refresh token rotation + CSRF, opaque single-use `qr_token` SVGs (`segno`), row-locked (`FOR UPDATE`) atomic admission, duplicate-scan rejection, Redis-backed ticket-issuance rate limits (`429` + `Retry-After`), and concurrent active demo-pass protection. | Uses demonstration admission passes rather than a commercial primary/secondary ticket resale marketplace; full commercial anti-scalping requires payment/KYC/resale hooks. |
| **Gate-Scan Throughput Monitoring** | **Implemented** | Admin endpoint (`GET /api/admin/venues/{venue_id}/ticket-throughput`) and Recharts dashboard tracking real validation attempts, admissions/min, peak throughput, duplicate/expired blocks, and per-gate scan breakdowns fed by WebSocket `ticket.validated` events. | Strictly separated in the UI and schema (`is_simulated_telemetry: false`) from simulated GateFlow queue estimates. |
| **Seat-Side Food Ordering (SeatServe)** | **Implemented with simulated data** | 4-step accessible mobile checkout (`FoodDrinksPage.jsx`), multi-vendor cart split atomically per kitchen under a shared checkout reference, immediate & IST scheduled delivery, live vendor/runner operational boards, and server-side INR pricing. | Checkout uses clearly labeled simulated payment (no live payment gateway card collection). |
| **Concession Stock Caching & Oversell Prevention** | **Implemented** | Upstash Redis venue+vendor-scoped concession menu/stock caching (`concessions:<venue_id>:vendor:<vendor_id>:menu`, configurable TTL), automatic cache invalidation on order create/cancel and vendor stock updates, plus atomic PostgreSQL `stock_quantity >= qty` conditional deduction. | Redis cache is strictly advisory for fast reads; PostgreSQL transaction row updates remain authoritative at checkout. |
| **Shuttle Reservations & Smart Parking** | **Implemented with simulated data** | Weighted entrance-aligned shuttle & parking recommendations, atomic row-locked shuttle seat booking/cancellation (`seats_remaining` restoration), and admin fleet/occupancy controls. | Shuttle seats & parking occupancy represent synthetic hackathon schedules/lots; parking areas are explicitly non-reservable informational lots. |
| **Find My Car — Parking Pin** | **Implemented** | Dedicated `parking_pins` PostgreSQL table (`(user_id, venue_id)` unique), manual floor/zone/slot/notes entry, optional explicit click-only browser GPS capture, permission-denied manual fallback, Google Maps directions link, map badge, and Arena Buddy recall. | Never captures GPS in the background; coordinates remain strictly private to the owning user. |
| **Real-Time Infrastructure & Event Sync** | **Functional equivalent** | Upstash Redis (rate limits, read cache, single-use WS tickets, Buddy action staging), MongoDB Atlas (`operational_events`, domain collections, `ai_conversations`), authenticated FastAPI WebSockets, and a PostgreSQL `outbox_events` table with bounded retry flushing. | Application-level WebSockets + transactional `OutboxEvent` flushing provide durable post-commit sync without Kafka/Debezium. **True database-level WAL/Debezium CDC is not implemented** (see Section 3). |
| **Legacy Java Box-Office Integration** | **Proposed architecture** | Full integration contract, mTLS/token auth model, network topology, failure fallback, and Mermaid diagram in [docs/legacy-integration.md](file:///c:/Users/saira/OneDrive/Desktop/projects/arena360/docs/legacy-integration.md). | Designed for the hackathon PPT architecture slide per revised Milestone 9 scope; no separate production Java service is deployed. |
| **Agentic AI & Universal Multi-Venue Support** *(Beyond Brief)* | **Implemented** | Google Gemini Flash (`google-genai`) Arena Buddy with 23 allowlisted Pydantic-validated tools (including bag rules, saved car pins, concession stock, and two-step confirmed food/shuttle booking) across 5 distinct venue types (stadium, water park, amusement park, resort, concert pavilion). | Requires `GEMINI_API_KEY`; automatically falls back to deterministic live-service rule responses if quota/network fails. |

---

## 3. Event Publication vs. Transactional Outbox vs. Database CDC

ARENA360 avoids heavy streaming brokers (Kafka / Debezium) while clearly separating three distinct delivery patterns:

1. **Direct Application-Level Event Publication**: Post-commit code calls `realtime_service.sync_emit_event(...)` immediately after `db.commit()` to record sanitized MongoDB events and broadcast WebSocket frames. Fast and lightweight, though if the process crashes right after commit before emission, the notification can be missed.
2. **Lightweight Transactional Outbox (`outbox_events` table — Implemented for critical inventory/order events)**: Domain mutations stage an `OutboxEvent` row *inside the same PostgreSQL ACID transaction* as `FoodOrder`, `MenuItem` stock changes, `order.ready`, and `runner.assigned`. Right after commit, `flush_outbox_events(...)` delivers pending events and marks them `published` (with up to `outbox_max_attempts` retries on failure).
3. **Database-Level Change Data Capture (CDC — Not Implemented)**: True CDC (e.g., PostgreSQL logical replication slots streamed via Debezium + Kafka) captures arbitrary external SQL writes directly from the database Write-Ahead Log (WAL). ARENA360's outbox is application-driven rather than WAL-driven, so out-of-band direct SQL edits outside FastAPI services would not emit WebSocket events.
