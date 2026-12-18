# AI-Powered Employee Shuttle Reliability Platform

[![CI](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml)

Privacy-preserving employee shuttle management for reliable scheduling,
event-based pickup verification, automated alerts, analytics, and future
AI-assisted transport insights.

![HR dashboard](docs/screenshots/hr-dashboard.png)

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
- Activity log of every trip event on a date (`GET /api/events?service_date=`)
- Core resource APIs: create, list and fetch
  - cabs (`/api/cabs`)
  - drivers (`/api/drivers`)
  - routes with pickup geofence radius (`/api/routes`)
  - schedules linking a route, cab and driver (`/api/schedules?route_id=`)
- Trip lifecycle (`/api/trips`): daily trip generation, driver check-in,
  geofence-verified arrival, departure window enforcement, completion,
  cancellation, and a per-trip event audit trail
  ([state machine](docs/architecture.md#trip-state-machine))
- Automatic exception detection (`/api/exceptions`): missing check-in,
  delay, late arrival, missed pickup and trip not completed, plus early
  departure attempts and rider reports, in one HR feed filterable by date,
  severity and type ([rules](docs/architecture.md#exception-detection)).
  The app runs the rules itself every minute in the background
- Employee incident reports (`/api/trips/{id}/incidents`, `/api/incidents`):
  riders report a problem with a trip (cab did not arrive, left early, late,
  wrong cab, driver conduct, other); HR resolves it with a note and the
  reporter is notified ([details](docs/architecture.md#incident-reports))
- Employees API and route subscriptions (`/api/employees`,
  `/api/routes/{id}/subscribers`, `/api/employees/{id}/routes`)
- In-app notifications (`/api/notifications`): riders hear about trip
  confirmed, cab arrived, delays, cancellations and missed pickups; HR gets
  check-in, early departure, missed pickup, significant delay and
  incomplete-trip alerts ([details](docs/architecture.md#notifications))
- Domain model: employees, drivers, cabs, routes, schedules, trips, trip events
- Database migrations with Alembic (timezone-aware timestamps)
- Isolated test database for the API test suite
- CI on every push and pull request
- Reliability analytics (`/api/analytics?start=&end=`): on-time departure
  and arrival %, missed %, average delay, driver check-in compliance, early
  departure attempts and rider reports, overall and by day, route and
  driver ([definitions](docs/architecture.md#analytics))
- Web app with four views:
  - **HR operations board:** each route is a tray of trip slots, colour-coded
    by state, with live timers (departs in, at pickup for, on the way for).
    One click opens a trip drawer with its timeline and a cancel action
    ([screenshot](docs/screenshots/trip-drawer.png)). Alongside: a live
    activity log, the exceptions feed, the HR inbox, summary tiles, filters
    and CSV export of the day's trips and exceptions, plus a Reports tab to
    resolve rider reports
  - **Analytics:** KPI tiles against targets, daily trend charts, sortable
    route and driver tables, CSV export
    ([screenshot](docs/screenshots/analytics.png))
  - **Employee:** today's shuttles on their routes as live slots, "Report a
    problem" on each shuttle, their reports, route subscriptions and
    notifications
    ([screenshot](docs/screenshots/employee-view.png))
  - **Driver:** check in, arrive (one location reading, on tap), depart,
    complete and cancel, with the next step highlighted
- Demo seed script (`backend/scripts/seed_demo.py`) and a history simulator
  (`backend/scripts/simulate_history.py`) that plays past weeks through the
  real domain services

## Project structure

```text
backend/
  app/
    api/        # routers (HTTP layer)
    db/         # engine, session, declarative base
    models/     # SQLAlchemy models
    services/   # domain logic (trips, geofence, exceptions, notifications)
    core/       # settings and clock
    schemas/    # Pydantic request/response schemas
  migrations/   # Alembic migration scripts
  scripts/      # demo seed script
  tests/
frontend/
  src/
    api/        # typed API client
    components/ # shared UI (inbox, timeline, badges)
    lib/        # data hook, formatting, trip joins
    views/      # HR dashboard, employee and driver views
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

# Demo data (in a second terminal, from backend/, with the API running)
python scripts/seed_demo.py
python scripts/simulate_history.py   # 4 weeks of past trips for analytics

# Frontend
cd frontend
npm install
npm run dev                      # http://localhost:5173 (proxies /api to :8000)
```

Full setup, including PostgreSQL via Docker, is in
[`docs/development.md`](docs/development.md).

## Documentation

- [Product requirements](docs/requirements.md)
- [System architecture](docs/architecture.md)
- [Data model](docs/data-model.md)
- [Development guide](docs/development.md)
