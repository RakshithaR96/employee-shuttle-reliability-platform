# Development Guide

## Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # macOS / Linux
# source .venv/Scripts/activate    # Windows (Git Bash)
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

- API root: http://localhost:8000/
- Health check: http://localhost:8000/api/health
- Interactive docs: http://localhost:8000/docs

Run backend commands from `backend/`. Without `DATABASE_URL` set, the app uses
`sqlite:///./shuttle_dev.db` relative to the current directory.

`requirements.txt` holds runtime dependencies only (used by the Docker image);
`requirements-dev.txt` adds pytest, httpx and Ruff.

### Tests and linting

```bash
pytest
ruff check .
ruff format .
```

Tests use a throwaway SQLite database and never touch the development database.

### Demo data

With the API running, fill an empty database with demo routes, cabs,
drivers, schedules, employees and today's trips:

```bash
python scripts/seed_demo.py                  # targets http://localhost:8000
python scripts/seed_demo.py --base-url URL   # another server
```

It refuses to run if routes already exist.

For the analytics page, add past weeks of trips:

```bash
python scripts/simulate_history.py               # last 28 days, Sundays off
python scripts/simulate_history.py --days 56 --seed 3
```

This plays each past trip through the real services (check-in, arrival,
departure, reliability rules, rider reports) with past timestamps, using
per-driver reliability profiles and one bad week on a route. It writes to
the database directly, so run it from `backend/` with the same
`DATABASE_URL` as the API. It runs only once per database. To start over, delete
`backend/shuttle_dev.db` and run `alembic upgrade head`.

## Frontend

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
npm run build    # type-check and production build
```

The dev server proxies `/api` to the backend on `http://localhost:8000`
(`vite.config.ts`), so start the backend first. The app has three views,
switched with the tabs (or `#hr`, `#employee`, `#driver` in the URL):

- **HR operations board:** pick a service date and generate its trips. The
  reliability checks run by themselves every minute; "Check now" runs them
  immediately. Click a trip slot (or an activity log entry) to open
  its drawer. Timers tick every second; data refreshes every 15 seconds.
  "Trips CSV" and the exceptions tab's "CSV" download the day's report.
- **Employee:** a demo switcher picks the employee (there is no sign-in yet).
- **Driver:** the arrival button reads the device location once. Leave the
  demo toggle on to send the pickup point's coordinates instead, so arrival
  passes the geofence on a laptop.

Times are shown in `Asia/Kolkata`, matching the backend's default
`SERVICE_TIMEZONE` (`src/lib/format.ts`).

## PostgreSQL

```bash
docker compose up -d db
```

To run the backend on your machine against it, copy `.env.example` to `.env`
or export the URL:

```bash
export DATABASE_URL=postgresql+psycopg://shuttle:shuttle_dev_password@localhost:5432/shuttle
```

To run the full stack in containers:

```bash
docker compose up --build
```

The database password in `docker-compose.yml` is development-only.

## Database migrations

The schema is managed with [Alembic](https://alembic.sqlalchemy.org/). The app
does not create tables on startup.

```bash
alembic upgrade head                                 # apply all migrations
alembic revision --autogenerate -m "add drivers api"  # after changing a model
alembic downgrade -1                                 # undo the last migration
alembic current                                      # show the applied revision
```

After `--autogenerate`, always read the generated file in
`migrations/versions/` before committing it. `tests/test_migrations.py` fails
if the models and migrations get out of sync.

The Docker image runs `alembic upgrade head` before starting the API.

**Upgrading an existing local database:** databases created before Alembic was
added have no migration history. Delete `backend/shuttle_dev.db` (or run
`docker compose down -v` for Postgres) and run `alembic upgrade head`.

## Privacy

The application does not continuously track drivers. Location is read once,
when the driver taps Arrived, and stored only if it is inside the pickup
geofence.
