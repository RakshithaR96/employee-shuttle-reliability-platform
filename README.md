# AI-Powered Employee Shuttle Reliability Platform

[![CI](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml)

Privacy-preserving employee shuttle management for reliable scheduling,
event-based pickup verification, automated alerts, analytics, and future
AI-assisted transport insights.

## Privacy principle

The platform is designed around **event-based location verification**, not
continuous driver tracking. Location is only used to verify a defined event,
such as a cab arriving at a pickup point.

## Tech stack

| Layer    | Technology                                      |
| -------- | ----------------------------------------------- |
| Backend  | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 |
| Frontend | React 19, TypeScript, Vite                      |
| Database | PostgreSQL 17 (SQLite for local dev and tests)  |
| Tooling  | Docker Compose, pytest, Ruff, GitHub Actions    |

## Current status

- Health endpoint: `GET /api/health`
- Core resource APIs: create, list and fetch
  - cabs (`/api/cabs`)
  - drivers (`/api/drivers`)
  - routes with pickup geofence radius (`/api/routes`)
  - schedules linking a route, cab and driver (`/api/schedules?route_id=`)
- Trip lifecycle (`/api/trips`): daily trip generation, driver check-in,
  geofence-verified arrival, departure window enforcement, completion,
  cancellation, and a per-trip event audit trail
  ([state machine](docs/architecture.md#trip-state-machine))
- Automatic exception detection (`/api/exceptions`): missing check-in, late
  arrival, missed pickup and trip not completed, plus early departure
  attempts, in one HR feed filterable by date, severity and type
  ([rules](docs/architecture.md#exception-detection))
- Employees API and route subscriptions (`/api/employees`,
  `/api/routes/{id}/subscribers`)
- In-app notifications (`/api/notifications`): riders hear about trip
  confirmed, cab arrived, delays, cancellations and missed pickups; HR gets
  check-in, early departure, missed pickup, significant delay and
  incomplete-trip alerts ([details](docs/architecture.md#notifications))
- Domain model: employees, drivers, cabs, routes, schedules, trips, trip events
- Database migrations with Alembic (timezone-aware timestamps)
- Isolated test database for the API test suite
- CI on every push and pull request
- Landing page for the web frontend

## Project structure

```text
backend/
  app/
    api/        # routers (HTTP layer)
    db/         # engine, session, declarative base
    models/     # SQLAlchemy models
    services/   # domain logic (trip lifecycle, geofence)
    core/       # settings and clock
    schemas/    # Pydantic request/response schemas
  migrations/   # Alembic migration scripts
  tests/
frontend/
  src/
docs/           # requirements, architecture, data model, dev guide
```

## Quick start

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements-dev.txt
alembic upgrade head             # create the database schema
uvicorn app.main:app --reload    # http://localhost:8000/docs

# Frontend
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Full setup, including PostgreSQL via Docker, is in
[`docs/development.md`](docs/development.md).

## Documentation

- [Product requirements](docs/requirements.md)
- [System architecture](docs/architecture.md)
- [Data model](docs/data-model.md)
- [Development guide](docs/development.md)
