# ARENA360 Backend (Milestone 2+)

This directory is reserved for the ARENA360 Python FastAPI service.

## Milestone 1 Status
- **Not implemented in Milestone 1** per project scope.
- No external databases, Redis instances, WebSockets, JWT auth, or Gemini AI keys are configured yet.

## Planned Architecture (Milestone 2+)
- **Framework**: Python FastAPI
- **Relational Store**: Neon PostgreSQL (tickets, orders, shuttle bookings, users)
- **Document Store**: MongoDB Atlas (menu catalogs, stadium layouts, assistant transcripts)
- **Cache & Queues**: Upstash Redis (gate wait-time streams, rate limiting)
- **Real-time**: WebSockets (live gate telemetry, order status updates, admin feed)
- **AI**: Gemini AI orchestration for Arena Buddy and operational recommendations
