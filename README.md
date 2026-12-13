# ARENA360

### Enjoy more. Wait less.

An intelligent, multi-venue experience platform that brings together smart entry management, location-based food delivery, digital passes, transportation and agentic AI in one unified application.

## Overview

ARENA360 addresses the challenges of long entry queues, crowded food counters and inefficient transportation at large entertainment venues.

The platform supports stadiums, water parks, amusement parks, resorts and concert venues through a configurable, venue-aware architecture.

## Core Features

### SeatServe
- Food delivery directly to seats, tables, cabanas and designated locations.
- Multi-vendor ordering and unified checkout.
- Immediate and scheduled orders.
- Real-time order tracking.
- Vendor kitchen management and inventory controls.
- Runner delivery management.

### GateFlow
- Dynamic entrance recommendations.
- Estimated queue waiting times.
- Queue forecasting for 5, 15 and 30 minutes.
- Intelligent gate redistribution.
- Accessibility-aware entrance selection.
- Congestion monitoring and administrative alerts.
- Venue-specific security and bag checklists.

### Arena Buddy — Agentic AI
- Gemini-powered conversational assistant.
- Context-aware venue recommendations.
- Menu discovery and order tracking.
- Entrance and transportation assistance.
- Food ordering and shuttle booking with explicit user confirmation.
- Conversation history and rule-based fallback.

### Digital Passes
- Secure QR-based venue passes.
- Ticket validity and eligibility checks.
- Duplicate entry prevention.
- Multi-venue visitor access.
- Gate validation dashboard.

### Shuttle & Parking
- Shuttle recommendations and reservations.
- Seat availability monitoring.
- Parking recommendations.
- Find My Car with private parking pins.

### Administration
- Venue-specific command center.
- Live congestion monitoring.
- Ticket validation throughput.
- Vendor and runner operations.
- Role-based access control.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS |
| UI & Visualization | Lucide React, Recharts |
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Relational Database | Neon PostgreSQL |
| Document Database | MongoDB Atlas |
| Caching | Upstash Redis |
| Artificial Intelligence | Google Gemini API |
| Real-Time Communication | WebSockets |
| Authentication | JWT, Argon2id |
| Testing | Pytest, Oxlint |
| Version Control | Git, GitHub |

## System Architecture

```mermaid
flowchart TD
    U[Visitors and Venue Staff] --> F[React Frontend]
    F <-->|REST API and WebSockets| B[FastAPI Backend]

    B --> S[SeatServe]
    B --> G[GateFlow]
    B --> T[Digital Passes]
    B --> M[Shuttle and Parking]
    B --> A[Arena Buddy]

    S --> P[(Neon PostgreSQL)]
    G --> P
    T --> P
    M --> P

    B --> R[(Upstash Redis)]
    B --> D[(MongoDB Atlas)]
    A --> AI[Gemini API]
    A --> B

    T -. Proposed Integration .-> J[Legacy Java Box Office and Turnstiles]
```

## Design Decisions

- **Modular architecture:** Separates business domains while maintaining a unified codebase.
- **Polyglot persistence:** Uses different database technologies according to workload requirements.
- **Transactional consistency:** Protects food inventory, ticket validation and shuttle reservations.
- **Real-time communication:** Uses WebSockets to distribute application updates.
- **Human-in-the-loop AI:** Requires explicit confirmation before AI-assisted transactions.
- **Accessibility:** Incorporates accessible entrance recommendations and responsive interfaces.
- **Multi-venue support:** Adapts workflows and terminology to different venue categories.

## Supported Demo Venues

| Venue | Category | Location |
|---|---|---|
| Kaveri Arena | Stadium | Bengaluru |
| Neela Lagoon | Water Park | Goa |
| Aravalli Adventure Park | Amusement Park | Pune |
| Bayview Coastal Resort | Resort | Kovalam |
| Deccan Live Pavilion | Concert Venue | Hyderabad |

All five venues are fictional demonstration environments.

## Getting Started

### Prerequisites

- Node.js and npm
- Python
- Git
- Neon PostgreSQL account
- MongoDB Atlas account
- Upstash Redis account
- Gemini API key

### Clone the Repository

```bash
git clone https://github.com/sairazacrozan/arena360.git
cd arena360
```

### Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a local `.env` file using the repository's environment configuration template.

Configure the required database connections, authentication secrets and external service credentials before starting the backend.

### Environment Configuration

The application uses environment variables including:

```env
ENVIRONMENT=development

DATABASE_URL=
DATABASE_URL_UNPOOLED=
DEV_DATABASE_URL=
DEV_DATABASE_URL_UNPOOLED=

JWT_SECRET_KEY=
DEMO_ACCOUNT_PASSWORD=

UPSTASH_REDIS_REST_URL=
UPSTASH_REDIS_REST_TOKEN=

MONGODB_URI=
MONGODB_DATABASE=arena360_events

GEMINI_API_KEY=
GEMINI_MODEL=

ENABLE_DEMO_MUTATIONS=true
ENABLE_BACKGROUND_TELEMETRY_SIM=true
GATEFLOW_SIM_INTERVAL_SECONDS=60
```

Never commit real credentials or API keys to version control.

### Database Migrations

After configuring the development database:

```powershell
.\.venv\Scripts\python.exe -m alembic -x target=development upgrade head
```

Initialize demonstration data using the repository's seed procedure.

### Run the Backend

```powershell
$env:ENVIRONMENT = "development"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Run the Frontend

Open a separate terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

## Local Application URLs

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://127.0.0.1:8000 |
| API Documentation | http://127.0.0.1:8000/docs |
| Health Check | http://127.0.0.1:8000/api/health |

## Demo Accounts

| Role | Email |
|---|---|
| Visitor | visitor.kaveri@arena360.demo |
| Administrator | admin.kaveri@arena360.demo |
| Vendor | vendor.v-st-1@arena360.demo |
| Runner | runner.kaveri@arena360.demo |
| Gate Staff | staff.kaveri@arena360.demo |

Demo accounts require the configured `DEMO_ACCOUNT_PASSWORD` and initialized demonstration data.

## Security

- Argon2id password hashing.
- JWT-based authentication.
- Protected refresh sessions.
- Role-based authorization.
- Venue-scoped staff access.
- Redis-backed rate limiting.
- Opaque QR ticket tokens.
- Atomic ticket validation.
- Transactional inventory and reservation management.
- Explicit confirmation for AI-assisted transactions.

## Scalability Strategy

The current implementation provides a modular backend, database connection pooling, Redis caching, WebSocket communication and transactional event outbox.

Proposed enterprise-scale improvements include:

- Horizontal backend scaling.
- Distributed WebSocket infrastructure.
- Event streaming and change data capture.
- Independent service deployment.
- Database read replicas.
- Load balancing and CDN integration.
- Independently deployable micro-frontends.

These improvements represent future production scaling strategies rather than completed infrastructure.

## Legacy System Integration

ARENA360 proposes an integration architecture for existing on-premise Java-based stadium box-office and turnstile systems.

The proposed integration uses a secure adapter layer to exchange ticket validation requests and admission events with legacy infrastructure.

Java is not part of the current application implementation.

Detailed documentation:

- [Legacy Integration Plan](docs/legacy-integration.md)
- [Problem Statement Compliance](docs/problem-statement-compliance.md)

## Testing

Frontend validation:

```bash
npm run lint
npm run build
```

Backend testing:

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

The project has undergone functional, integration, authentication, authorization and browser-based workflow testing.

## Current Limitations

- Venue telemetry and parking occupancy are simulated.
- Demonstration passes are not commercially purchased tickets.
- No live payment gateway is integrated.
- Legacy Java integration is an architectural proposal.
- WebSocket distribution currently operates within a single backend process.
- Native CDC and distributed event streaming are future improvements.
- Real-world stadium performance has not been independently measured.

## Future Scope

- Live turnstile and IoT sensor integration.
- Predictive crowd management using real venue data.
- Commercial ticketing and payment integration.
- Native mobile applications.
- Distributed event processing.
- Advanced anti-scalping mechanisms.

## Developer

**Saira Zac Rozan**

B.Tech Student | Developer | Tech Enthusiast

GitHub: https://github.com/sairazacrozan

---

**ARENA360 — Enjoy more. Wait less.**