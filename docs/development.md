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

## Frontend

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
npm run build    # type-check and production build
```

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

The application does not continuously track drivers. GPS verification will be
introduced later as an event-based capability for defined trip events.
