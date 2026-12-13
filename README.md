# ARENA360 — Human-Centered Venue Companion & Real-Time Operations Platform

**Enjoy more. Wait less.**  
Spend less time in queues and more time enjoying your day across stadiums, water parks, amusement parks, coastal resorts, and concert pavilions.

---

## Core Product Pillars

1. **SeatServe** — Multi-vendor food ordering delivered to seats, tables, cabanas, loungers, or designated delivery zones, with scheduled/immediate IST delivery and live vendor & runner workflows.
2. **GateFlow** — Deterministic entrance queue estimation, 5/15/30-minute heuristic congestion forecasting, ticket- and accessibility-aware entrance recommendations, bounded crowd redistribution, and operations alerting.
3. **Shuttle & Parking** — GateFlow-aligned post-event shuttle seat reservations, occupancy-aware parking recommendations, and operator fleet controls.
4. **Digital Venue Passes & RBAC** — Argon2id + short-lived JWT authentication, HttpOnly refresh cookie rotation with CSRF protection, single-use opaque QR validation, and multi-venue visitor exploration.

---

## Real-Time Architecture (Milestone 7)

ARENA360 combines **PostgreSQL** (transactional truth), **Upstash Redis** (distributed edge state & cache), **MongoDB Atlas** (sanitized operational event store), and **authenticated FastAPI WebSockets** (live push updates to React UIs).

```text
React + Vite Frontend (WebSocket client + REST polling fallback)
        │
        ├── POST /api/ws/ticket (JWT Bearer auth) ──► FastAPI /api/ws
        ├── REST API (/api/*) ──────────────────────► FastAPI + SQLAlchemy ──► Neon PostgreSQL (Source of Truth)
        │                                                       │
        │                                                       ├── Upstash Redis (Rate limit, read cache, WS tickets)
        │                                                       ├── MongoDB Atlas (`arena360_events` event logs)
        │                                                       └── WebSocketEventManager (Post-commit broadcast)
```

### Upstash Redis Responsibilities

- **Distributed Login Rate Limiting**: Enforces `5` failed login attempts per `300s` across workers using SHA-256 hashed keys under `arena360:<environment>:ratelimit:login:<hash>`, automatically falling back to the in-process `LoginRateLimiter` when Redis is unreachable.
- **Short-Lived Read-Only Caching**: Caches strictly public venue catalogs (`60s` TTL) and unauthenticated public GateFlow summaries (`20s` TTL), invalidated automatically after admin gate updates, queue simulations, shuttle/parking updates, and automated telemetry ticks. Private tickets, orders, and user-specific recommendations are never cached.
- **Single-Use WebSocket Tickets**: Exchanges Bearer JWTs (`POST /api/ws/ticket`) for opaque `30s` tickets consumed atomically via `GETDEL` on WebSocket handshake (`GET /api/ws`), with in-memory fallback when Redis is disabled or unavailable.

### MongoDB Atlas Responsibilities

Uses `arena360_events` with idempotent index setup (`ensure_indexes()`):

- `operational_events`: Unified sanitized audit trail (`venue_id`, `event_type`, `entity_id`, `timestamp`) for orders, gate events, ticket validations, and transport actions.
- `gate_telemetry`: Gate telemetry updates, congestion alerts, and recommendation logs with a configurable TTL index (`expires_at`, default `86400s`).
- `order_events`: SeatServe order lifecycle transitions (`order.created`, `order.status_changed`).
- `transport_events`: Shuttle availability/reservations and parking occupancy changes (`shuttle.*`, `parking.*`).

All collections enforce unique `event_id` deduplication indexes and recursively strip sensitive keys (`password`, `qr_token`, `access_token`, `refresh_token`, `email`, `secret`). MongoDB is strictly supplementary; failures are logged cleanly without rolling back or failing committed PostgreSQL transactions.

### WebSocket Event Flow

1. Authenticated client requests `POST /api/ws/ticket` with its Bearer JWT.
2. Client connects to `ws://<host>/api/ws?ticket=<opaque_ticket>&venue_id=<venue_id>`.
3. Backend verifies and consumes the single-use ticket, enforcing strict venue isolation for `admin`, `vendor`, `runner`, and `gate_staff` roles (closing unauthorized cross-venue sockets with `4403`). Visitors can switch venues via `{"type": "subscribe", "venue_id": "..."}`.
4. After PostgreSQL transactions commit, `realtime_service` emits scoped events (`order.created`, `order.status_changed`, `gate.telemetry_updated`, `gate.congestion_changed`, `gate.alert_created`, `shuttle.availability_changed`, `shuttle.reservation_created`, `shuttle.reservation_cancelled`, `parking.occupancy_changed`).
   - Private `order.*` and `shuttle.reservation_*` events only go to the owning visitor, matching vendor/runner, or venue admin.
   - Sanitized venue-wide capacity updates (`gate.telemetry_updated`, `shuttle.availability_changed`, `parking.occupancy_changed`) update subscribed venue visitors cleanly without exposing personal records.
5. Frontend `ArenaRealtimeClient` maintains heartbeats, deduplicates by `event_id`, reconnects with exponential backoff (`1s` to `15s`), updates the UI indicator (`Live updates` / `Reconnecting` / `Periodic updates`), and keeps REST polling enabled automatically whenever WebSockets are offline.

---

## Environment Configuration (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and configure placeholders locally (never commit `.env` or real credentials):

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST-pooler.REGION.aws.neon.tech/neondb?sslmode=require
DATABASE_URL_UNPOOLED=postgresql+psycopg://USER:PASSWORD@HOST.REGION.aws.neon.tech/neondb?sslmode=require
DEV_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@DEV-HOST-pooler.REGION.aws.neon.tech/neondb?sslmode=require
DEV_DATABASE_URL_UNPOOLED=postgresql+psycopg://USER:PASSWORD@DEV-HOST.REGION.aws.neon.tech/neondb?sslmode=require
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ENVIRONMENT=development
JWT_SECRET_KEY=replace-with-long-random-secret
DEMO_ACCOUNT_PASSWORD=replace-with-local-demo-password
ENABLE_DEMO_MUTATIONS=true
ENABLE_BACKGROUND_TELEMETRY_SIM=true
GATEFLOW_SIM_INTERVAL_SECONDS=60
UPSTASH_REDIS_REST_URL=https://your-redis-instance.upstash.io
UPSTASH_REDIS_REST_TOKEN=your-upstash-redis-rest-token
REDIS_TIMEOUT_SECONDS=3.0
REDIS_VENUE_CACHE_TTL_SECONDS=60
REDIS_GATEFLOW_CACHE_TTL_SECONDS=20
WS_TICKET_TTL_SECONDS=30
MONGODB_URI=mongodb+srv://USER:PASSWORD@cluster.mongodb.net/?retryWrites=true&w=majority
MONGODB_DATABASE=arena360_events
MONGO_TIMEOUT_MS=3000
MONGO_TELEMETRY_RETENTION_SECONDS=86400
```

Check `GET /health` or `GET /api/health` for sanitized service status across `postgresql`, `redis`, `mongodb`, `websocket_manager`, and `telemetry_worker`.

---

## Local Startup Commands (Windows PowerShell)

### 1. Backend (FastAPI + Neon Development)

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (React + Vite Same-Origin API & WS Proxy)

```powershell
cd frontend
npm run dev -- --port 5173
```

Open `http://localhost:5173`.

---

## Infrastructure Fallback Behavior & Known Limitations

- **Graceful Degradation**: If Upstash Redis or MongoDB Atlas is disabled, misconfigured, or experiencing network timeouts, ARENA360 uses circuit breakers (`15s` Redis, `30s` MongoDB) and in-memory fallbacks so Neon PostgreSQL transactions, authentication, SeatServe checkout, GateFlow recommendations, and shuttle bookings keep operating normally.
- **Single-Process WebSocket Delivery**: `WebSocketEventManager` stores active sockets in-process for hackathon MVP deployment (`uvicorn` with 1 worker). Running multiple backend worker processes would require adding Redis Pub/Sub fan-out between workers.
- **Demonstration Data Scope**: Venue catalogs, queue telemetry ticks, simulated parking occupancy, and demonstration checkout/passes are synthetic hackathon datasets, not live venue sensor hardware or real payment gateways. Arena Buddy AI integration and legacy integrations remain outside Milestone 7 scope.
