import os
import tempfile
from collections.abc import Generator

# Must be set before any `app.*` import: app/db/session.py reads DATABASE_URL
# at import time. Pointing it at a throwaway file guarantees tests never touch
# the development database (sqlite:///./shuttle_dev.db).
_TEST_DB_DIR = tempfile.mkdtemp(prefix="shuttle_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_DIR}/test.db"
# No background reliability sweeps during tests (they would use the real
# clock); tests/test_scheduler.py turns it on where it is under test.
os.environ["RELIABILITY_CHECK_INTERVAL_SECONDS"] = "0"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.session import SessionLocal, engine, get_db
from app.main import app


def _override_get_db() -> Generator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client() -> Generator[TestClient]:
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
