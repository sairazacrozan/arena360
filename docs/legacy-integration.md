# Proposed Legacy Java Ticket Validation Integration Architecture

> **Status: Proposed Integration Architecture (Hackathon PPT Deliverable Only)**  
> This document describes a proposed enterprise integration blueprint for connecting ARENA360 to an existing on-premise venue box-office or turnstile platform. **No separate Java service is deployed in the live Milestone 9 runtime.** In the active ARENA360 application, all ticket validation executes authoritatively inside FastAPI and Neon PostgreSQL.

---

## 1. End-to-End Architecture Diagram

```mermaid
flowchart LR
    UI["ARENA360 Frontend\n(React + Vite · Staff & Visitor UI)"]
    API["FastAPI Backend\n(JWT Auth, RBAC, Atomic Ticket State)"]
    PG[("Neon PostgreSQL\nAuthoritative Tickets & Outbox")]
    ADAPTER["Secure Legacy API Adapter\n(Bounded Timeout & Policy Engine)"]
    TUNNEL["Encrypted Private Link\n(mTLS / WireGuard / VPC Peering)"]
    JAVA["On-Premise Java Service\n(Box-Office & Turnstile Core)"]
    AUDIT[("MongoDB Atlas\nSanitized operational_events")]
    WS["Authenticated WebSockets\n(Gate Staff & Admin Feed)"]

    UI -->|"HTTPS + Bearer JWT"| API
    API <-->|"Row-Locked SELECT FOR UPDATE"| PG
    API -->|"Post-Commit Audit"| AUDIT
    API -->|"Scoped ticket.validated"| WS
    API -->|"Signed Context + Service Token"| ADAPTER
    ADAPTER -->|"Encrypted Channel"| TUNNEL
    TUNNEL -->|"POST /api/legacy/validate-ticket"| JAVA
```

---

## 2. Responsibility Split & Authority Model

| Layer | Responsibility | Source of Truth / Guardrails |
| :--- | :--- | :--- |
| **ARENA360 Frontend** | Displays visitor QR passes and staff validation controls | Never holds service-to-service secrets or connects directly to legacy endpoints |
| **FastAPI Backend** | Authentication (JWT + RBAC), venue scoping, pass lookup, atomic admission, rate limits | **Final Authority** — never allows a positive legacy hint to override an expired/ineligible/used pass |
| **Secure Legacy API Adapter** | Translates internal pass state into minimal sanitized context, enforces timeouts & circuit breaking | Never receives raw `qr_token`, visitor emails, passwords, or JWTs |
| **On-Premise Java Box Office** | Legacy turnstile hardware / seat-manifest compatibility check | Read/advisory integration only; **never accesses or mutates Neon PostgreSQL directly** |

---

## 3. Verification Request & Response Contract (Proposed)

### Request (`POST /api/legacy/validate-ticket`)
FastAPI resolves an opaque scanned QR token (`qr_token`) or human-readable reference (`pass_code`) locally in PostgreSQL and forwards **only** sanitized non-PII attributes:

```json
{
  "ticket_reference": "A360-KVA-108-22",
  "venue_id": "kaveri-arena",
  "gate_id": "gate-c",
  "ticket_category": "Season Member Pass",
  "valid_from": "2026-12-13T04:00:00Z",
  "valid_until": "2026-12-14T04:00:00Z",
  "permitted_gate_ids": ["gate-b", "gate-c"]
}
```

### Response (`200 OK`)

```json
{
  "validation_reference": "LEG-VAL-8F21C09A3E",
  "compatible": true,
  "decision": "COMPATIBLE",
  "reason_code": "COMPATIBLE_TICKET",
  "message": "Ticket category and entrance match turnstile manifest.",
  "timestamp": "2026-12-13T06:00:12Z",
  "service_id": "venue-boxoffice-java-bridge"
}
```

Supported rejection `reason_code` outcomes: `COMPATIBLE_TICKET`, `EXPIRED_TICKET`, `UNSUPPORTED_TICKET_CATEGORY`, `VENUE_MISMATCH`, `GATE_RESTRICTION`, `INVALID_REQUEST`.

---

## 4. Security, Network & Failure Controls

1. **Service-to-Service Authentication**: Requests carry mutually verified mTLS certificates plus an HMAC/shared service secret (`X-Legacy-Service-Token`) rotated independently of visitor JWTs. Constant-time comparison prevents timing attacks.
2. **Secure Network Connectivity**: Traffic traverses private VPC peering or a site-to-site WireGuard tunnel to the stadium's local box-office VLAN; the Java endpoint is never exposed to the public internet.
3. **Identifier Mapping**: Visitor identities and `qr_token` values remain isolated inside ARENA360. The legacy bridge operates strictly on mapped `ticket_reference` and `gate_id` tokens.
4. **Duplicate-Entry Prevention**: FastAPI acquires a PostgreSQL transaction row lock (`SELECT ... FOR UPDATE`) and executes a conditional update (`WHERE id = :id AND entry_status = 'unused'`) so concurrent gate scans admit at most one entry regardless of legacy latency.
5. **Failure Handling & Standalone Mode**: Bounded connect/read timeouts (`2.0s`) and a short circuit breaker ensure slow or offline box-office networks do not block stadium gates. When unreachable, FastAPI logs `standalone_mode` and continues authoritative validation without lowering security checks.
6. **Audit Logging & Event Synchronization**: After PostgreSQL commits `TicketValidationLog`, ARENA360 records sanitized validation metadata in MongoDB `operational_events`, persists a `OutboxEvent` row for bounded retry delivery, and pushes live updates to same-venue `admin` and `gate_staff` WebSocket sessions. Proposed future box-office sync can bridge committed outbox events over an on-premise message broker if bidirectional turnstile counts are needed.
