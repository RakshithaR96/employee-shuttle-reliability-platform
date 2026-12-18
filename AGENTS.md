# AGENTS.md

## Commands

Backend (run from `backend/`):

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: source .venv/Scripts/activate
pip install -r requirements-dev.txt
alembic upgrade head            # create/upgrade the DB schema (required before first run)
uvicorn app.main:app --reload   # API on :8000, http://localhost:8000/api/health
python scripts/seed_demo.py     # demo data into an empty DB (API must be running)
python scripts/simulate_history.py  # past weeks of trips for analytics (writes the DB directly)
pytest                          # config in backend/pytest.ini (pythonpath=., testpaths=tests)
pytest tests/test_cabs_api.py::test_create_cab  # single test
ruff check . && ruff format .   # lint + format (config in backend/pyproject.toml)
```

Frontend (run from `frontend/`):

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # runs `tsc -b && vite build` — the only typecheck
```

DB: `docker compose up -d db` (Postgres 17 on :5432, db/user/pass all `shuttle`/`shuttle_dev_password`, dev-only creds).

## Gotchas

- `backend/app/db/session.py` defaults `DATABASE_URL` to `sqlite:///./shuttle_dev.db`, resolved against the **current working directory**, not the repo. Running pytest/uvicorn from the repo root creates/uses a root-level `shuttle_dev.db`. Always run backend commands from `backend/`; set `DATABASE_URL` explicitly when targeting Postgres.
- Tests are isolated: `backend/tests/conftest.py` points `DATABASE_URL` at a throwaway SQLite file before any `app.*` import, and API tests get their requests served through `app.dependency_overrides[get_db]` (a `client` fixture). Tests never touch the dev DB — keep it that way; use unique values (e.g. registration numbers) anyway.
- Schema is managed by **Alembic** (`backend/alembic.ini`, `backend/migrations/`). The app does NOT create tables at startup; run `alembic upgrade head`. The Docker image runs it automatically before uvicorn.
- After any model change: `alembic revision --autogenerate -m "..."`, review the generated file, commit it with the model change. `tests/test_migrations.py` fails if models and migrations drift. Generate against Postgres when possible (SQLite output uses batch ops).
- `migrations/env.py` uses the app's `engine`, so Alembic follows `DATABASE_URL` exactly like the app.
- `Base.metadata` has a constraint naming convention (`app/db/base.py`); don't name constraints ad hoc.
- Time-dependent logic takes `now` from the `utc_now` dependency (`app/core/clock.py`); tests override it via `app.dependency_overrides[utc_now]`. Never call `datetime.now()` inside services.
- Schedule departure times are wall-clock times in `SERVICE_TIMEZONE` (env, default `Asia/Kolkata`; `tzdata` is a dependency so this works on Windows).
- The app sweeps the reliability rules in the background every `RELIABILITY_CHECK_INTERVAL_SECONDS` (lifespan in `app/main.py`, `services/scheduler.py`). `tests/conftest.py` sets it to 0 so tests never sweep on the real clock.
- Reliability exceptions are `TripEvent`s (types in `EXCEPTION_EVENT_TYPES`); `services/exceptions.py` must stay idempotent (each rule fires at most once per trip). Stored timestamps can come back naive from SQLite: compare them via `as_utc()`.
- Notifications are created inside `record_event` (`services/notifications.py`), in the same transaction as their event; don't create them anywhere else.
- All timestamp columns are `DateTime(timezone=True)`; keep new ones the same and store UTC. Services store the `now` they are given: always pass UTC (SQLite drops the timezone, so an IST time would be read back as UTC).
- Tests still build the schema with `Base.metadata.create_all` (fast); the migration tests cover Alembic separately.
- Backend lint/format is Ruff (`backend/pyproject.toml`). No frontend linter yet. CI (`.github/workflows/ci.yml`) runs `ruff check`, `ruff format --check`, `pytest` and `npm run build` on every push to `main` and every PR — run the same locally before pushing.
- `requirements.txt` is runtime-only (Docker image); dev/test tools live in `requirements-dev.txt`.
- `docker-compose.yml` is the only place backend env is wired (`DATABASE_URL` pointed at the `db` service); `.env.example` shows the localhost Postgres URL for host-side runs. Postgres URLs use the psycopg 3 driver: `postgresql+psycopg://...`.

## Project shape

- `backend/app`: FastAPI app. Entry: `app/main.py`. Routers in `app/api/routers/` (analytics, cabs, drivers, employees, events, routes, schedules, trips, exceptions, incidents, notifications; shared `DbSession` dependency in `app/api/deps.py`), domain logic in `app/services/` (routers stay thin and map service exceptions to HTTP codes), settings/clock in `app/core/`, SQLAlchemy models in `app/models/`, Pydantic schemas in `app/schemas/`, session/engine in `app/db/`.
- `frontend/src`: Vite + React 19 + TS, no router or UI library. `App.tsx` switches four views by URL hash (`views/`: HR operations board, analytics, employee, driver) next to a collapsible `Sidebar`; live timers come from `lib/live.ts` (`useNow`, `liveState`), CSV export from `lib/report.ts`; `api/client.ts` is the only place that calls the backend; `lib/` holds the data hook, trip joins and formatting. The dev server proxies `/api` to :8000.
- Routes are metro-office pairs: `office_to_metro` trips pick up at the route's *destination*. Use `pickup_point()` (`services/geo.py`) / `pickupFor()` (`frontend/src/lib/directory.ts`), never `route.pickup_*` directly.
- `docs/`: `architecture.md`, `data-model.md`, `development.md`, `requirements.md`. Executable config beats these if they drift.

## Development rules

- Preserve the existing architecture.
- Prefer small, focused changes.
- Add/update tests for new backend behavior.
- Never modify tests simply to make implementation pass.
- Run pytest after backend changes.
- Do not commit or push unless explicitly requested.
- Do not introduce new frameworks/infrastructure without explaining why.
- Keep API routes, Pydantic schemas, SQLAlchemy models, and domain logic separated.
- Preserve the no-continuous-driver-tracking constraint.

## Hard constraint

Privacy: **no continuous driver tracking**. Location checks are only allowed as event-based verification (e.g. arrived-at-pickup geofence validation). Don't add streaming location endpoints. Today the only endpoint that accepts coordinates is `POST /api/trips/{id}/arrive`; coordinates are stored only when inside the geofence.
