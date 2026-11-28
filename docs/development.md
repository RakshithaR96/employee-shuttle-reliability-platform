# Development Guide

## Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # macOS / Linux
# source .venv/Scripts/activate    # Windows (Git Bash)
pip install -r requirements-dev.txt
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

## Database schema

Tables are created with `Base.metadata.create_all` on application startup.
There are no migrations yet, so after changing a model, delete the local SQLite
file (or recreate the Postgres volume).

## Privacy

The application does not continuously track drivers. GPS verification will be
introduced later as an event-based capability for defined trip events.
