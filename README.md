# Employee Shuttle Reliability Platform

[![CI](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/RakshithaR96/employee-shuttle-reliability-platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A privacy-first platform for office shuttles. Drivers record a few key
events; the system spots late cabs and missed pickups by itself, keeps
employees and HR informed, and turns the history into reliability analytics.
**There is no live GPS tracking.**

**▶ Live demo: [shuttle-reliability-demo.onrender.com](https://shuttle-reliability-demo.onrender.com)**
(sample data, shared by everyone with the link; if nobody has used it for a
while, the first load takes about a minute while the free server wakes up)

![HR operations board](docs/screenshots/hr-dashboard.png)

## The problem

Office shuttles fail in quiet ways: a cab leaves the pickup a couple of
minutes early, a driver is running late, a pickup is missed. When it
happens, there is rarely a clear record of what actually took place.

A common, practical workaround is a messaging group where drivers share
their live location for the duration of the trip, with riders and the
transport team following along. It works, but only while someone is
watching the map: nothing raises an alert when a cab is late or leaves
early, and nothing remains once the sharing ends, so a complaint can't be
checked later and reliability can't be measured. Dedicated GPS tracking
keeps a record, but by following drivers continuously.

Neither answers the question that matters: *did the cab do what it was
supposed to, when it was supposed to?*

## The approach: verify events, don't track people

The platform records the **events that matter** and checks each one when it
happens:

| Event | What the system checks |
| --- | --- |
| Driver checks in | Confirms the trip to riders; no check-in by the deadline warns HR |
| Cab arrives at pickup | **One** location reading, compared with the pickup geofence. Stored only if inside it |
| Cab departs | Not before the departure window; an early attempt is blocked and recorded |
| Trip completed | Rider count within the cab's capacity |

Everything else is inferred. A background job applies reliability rules
every minute: no check-in, running late, arrived late, **missed pickup**,
trip not completed. Each finding becomes part of the trip's audit trail and
notifies the right people, so HR sees problems as they happen and riders are
not left waiting at the stop.

## What each person sees

**HR: operations board.** Each route is a tray of trip slots, colour-coded
by state, with live timers ("departs in 14m", "at pickup 18s", "on the way
3m"). Click a trip for its full timeline. Alongside it: a live activity log,
the exceptions feed, rider reports to resolve, and an inbox. The day's trips
and exceptions export to CSV.

**HR: analytics.** On-time departure and arrival rates, missed pickups,
average delay, driver check-in compliance, early departure attempts and
rider reports for any date range, with daily trends and sortable
per-route and per-driver tables.

![Reliability analytics](docs/screenshots/analytics.png)

**Employees** see today's shuttles on the routes they ride, get notified
when the driver checks in, the cab arrives, it runs late, or a trip is
cancelled, and can report a problem in two taps. When HR resolves the
report, only that employee is told.

![Employee view](docs/screenshots/employee-view.png)

**Drivers** get one card per trip with the next step highlighted: check
in, arrived at pickup, depart, complete. Built for a phone.

<p align="center"><img src="docs/screenshots/driver-mobile.png" alt="Driver view on a phone" width="300"></p>

## How it works

```mermaid
flowchart LR
    D["Driver<br/>(phone)"] -->|check-in, arrive,<br/>depart, complete| API
    E["Employee"] -->|report a problem| API
    API["FastAPI<br/>trip lifecycle"] --> EV[("Trip events<br/>audit trail")]
    BG["Background job<br/>reliability rules,<br/>every minute"] --> EV
    EV --> N["Notifications<br/>employees and HR"]
    EV --> A["Analytics"]
    N --> W["Web app<br/>HR board, employee,<br/>driver, analytics"]
    A --> W
```

Every action and every rule finding is stored as a **trip event**. The
event log is the single source of truth: notifications are created in the
same database transaction as their event, the activity log and timelines
read it directly, and analytics are computed from it.

A trip moves through these states; each step records an event. Dashed
arrows are the endings: missed (set by the background job) or cancelled.

```mermaid
flowchart LR
    S([Scheduled]) -->|driver checks in| C([Driver checked in])
    S -->|arrive| A([Arrived])
    C -->|arrive<br/>geofence check| A
    A -->|depart<br/>not too early| D([Departed])
    D -->|complete| X([Completed])
    S -.-> M(["Missed<br/><small>no arrival by departure + 15 min</small>"])
    C -.-> M
    S -.-> Z(["Cancelled<br/><small>before departure</small>"])
    C -.-> Z
    A -.-> Z
```

The rules, thresholds, notification matrix and metric definitions are in
[`docs/architecture.md`](docs/architecture.md).

## Design decisions

- **Event-based verification instead of tracking.** The only endpoint that
  accepts coordinates is "arrived at pickup", and it keeps them only when
  they fall inside the geofence. This is a hard rule in the codebase.
- **Reliability rules are idempotent.** Each rule fires at most once per
  trip, so the background job can run every minute, overlap, or run on
  several instances without duplicate alerts.
- **The event log is the system of record.** Timelines, the activity log,
  notifications and analytics all derive from it, so they can never
  disagree.
- **Time is explicit.** Services take `now` as a parameter (never the system
  clock), which makes every rule testable to the second; timestamps are
  stored in UTC and schedules are wall-clock times in the service timezone.
- **Small dependency footprint.** The web app uses React and TypeScript with
  no UI or chart library: the board, drawer and SVG charts are hand-built.

## Quality

- 126 backend tests, including hand-calculated analytics scenarios, the
  background job and every trip transition and rule threshold
- Alembic migrations checked against the models in CI
- Accessibility audited with axe-core (WCAG 2 A/AA): no violations on any
  view or dialog; dialogs are fully keyboard-operable
- CI on every push and pull request: Ruff, pytest, TypeScript type-check
  and production build

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 |
| Frontend | React 19, TypeScript, Vite (no UI or chart libraries) |
| Database | PostgreSQL 17; SQLite for local development and tests |
| Tooling | pytest, Ruff, Docker Compose, GitHub Actions |

## Run it locally

You need Python 3.13 and Node.js 22.

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements-dev.txt
alembic upgrade head             # create the database
uvicorn app.main:app --reload    # API on http://localhost:8000 (docs at /docs)

# Demo data: in a second terminal, from backend/, with the API running
python scripts/seed_demo.py          # routes, cabs, drivers, employees, today's trips
python scripts/simulate_history.py   # four weeks of past trips for analytics

# Web app
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

PostgreSQL via Docker and other details are in the
[development guide](docs/development.md).

## Project structure

```text
backend/
  app/
    api/routers/  # HTTP layer (thin): trips, exceptions, incidents, analytics, ...
    services/     # domain logic: trip lifecycle, geofence, reliability rules,
                  #   background job, notifications, incidents, analytics
    models/       # SQLAlchemy models
    schemas/      # Pydantic request/response models
    core/         # settings and clock
  migrations/     # Alembic
  scripts/        # demo seed and history simulator
  tests/
frontend/src/
  views/          # HR board, analytics, employee, driver
  components/     # trip slot, drawer, timeline, inbox, charts, ...
  lib/            # live timers, data loading, CSV export, formatting
  api/            # typed API client
docs/             # requirements, architecture, data model, development guide
```

## Roadmap

- Sign-in with roles (HR, employee, driver), enforced on the server
- Admin screens for routes, schedules, cabs, drivers and employees
- Email and push delivery for notifications
- Reliability insights: statistical anomaly detection (a route or driver
  getting worse, unusual days) with an optional, locally run language model
  to write the weekly summary

## Documentation

- [Product requirements](docs/requirements.md)
- [System architecture](docs/architecture.md): rules, notifications, analytics definitions
- [Data model](docs/data-model.md)
- [Development guide](docs/development.md)

## License

[MIT](LICENSE)

## Author

Built by **Rakshitha R** · [rakshitha.ramaiah01@gmail.com](mailto:rakshitha.ramaiah01@gmail.com)
