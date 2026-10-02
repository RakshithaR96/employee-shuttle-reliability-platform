import os
import tempfile
from collections.abc import Generator

# Must be set before any `app.*` import: app/db/session.py reads DATABASE_URL
# at import time. Pointing it at a throwaway file guarantees tests never touch
# the development database (sqlite:///./shuttle_dev.db).
_TEST_DB_DIR = tempfile.mkdtemp(prefix="shuttle_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_DIR}/test.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.session import SessionLocal, engine, get_db
from app.main import app


def _override_get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
