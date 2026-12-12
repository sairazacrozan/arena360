# ARENA360 Backend (Milestone 2)

Python FastAPI + SQLAlchemy 2.0 + Psycopg 3 + Alembic backend for ARENA360 (**SeatServe** & **GateFlow**), backed by Neon PostgreSQL.

## Structure
- `app/main.py` — FastAPI application and CORS configuration
- `app/config.py` — Pydantic Settings loading `backend/.env`
- `app/database.py` — SQLAlchemy 2.0 engine & session management
- `app/models/` — Relational models (`shared.py`, `gateflow.py`, `seatserve.py`, `transportation.py`)
- `app/schemas/` — Pydantic v2 response schemas
- `app/services/` — Read-only query & GateFlow recommendation logic
- `app/routes/` — Health and REST API routes
- `alembic/` — Alembic migrations
- `seed.py` — Idempotent demonstration seed script for all 5 venues
- `tests/` — Pytest suite covering migrations, constraints, seeding, and API endpoints

## Local Commands

```bash
cd backend
.venv\Scripts\activate
pip install -r requirements.txt

# Run tests (isolated test database)
pytest

# Check offline PostgreSQL DDL
alembic upgrade head --sql

# Apply migrations & seed (use DEV_DATABASE_URL_UNPOOLED first!)
alembic upgrade head
python seed.py

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```
