from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.routers.cabs import router as cabs_router

# The database schema is managed by Alembic (`alembic upgrade head`), not
# created at startup.
app = FastAPI(
    title="Employee Shuttle Reliability Platform API",
    version="0.2.0",
    description="Privacy-preserving shuttle scheduling and reliability platform.",
)

app.include_router(health_router, prefix="/api")
app.include_router(cabs_router, prefix="/api")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "employee-shuttle-reliability-platform",
        "status": "running",
        "version": app.version,
    }
