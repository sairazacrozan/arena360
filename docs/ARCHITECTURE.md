# ARENA360 Architecture & Milestone Plan

**Central Message:** Spend less time in queues and more time enjoying your day.

## Milestone 1: Multi-Venue Frontend Foundation (Implemented)
- **Two Core Pillars**:
  - **SeatServe**: Location-based food ordering and delivery (`seat`, `table`, `cabana`, `lounger`, `delivery_zone`).
  - **GateFlow**: Entry gate queue monitoring, congestion prediction, dynamic visitor redistribution, interactive schematic venue maps, digital ticket validation, and accessible entrance guidance.
- **Reusable Configuration**: `frontend/src/data/venuesConfig.js` and `frontend/src/components/VenueProvider.jsx` power Stadium, Water Park, Amusement Park, Resort, and Event Venue profiles without hardcoded stadium assumptions.
- **Consumer Routes**: `/`, `/food`, `/seatserve`, `/gates`, `/buddy`, `/tickets`, `/shuttle-parking`.
- **Operational UI Shells**: `/admin` (GateFlow + SeatServe operations), `/vendor`, `/runner`.

## Milestone 2+ (Pending Explicit Request)
- Python FastAPI backend in `backend/`
- Neon PostgreSQL, MongoDB Atlas, Upstash Redis
- Congestion prediction algorithms & agentic redistribution workflows
- JWT authentication replacing the UI demo role switch
- WebSockets & Gemini AI integration
