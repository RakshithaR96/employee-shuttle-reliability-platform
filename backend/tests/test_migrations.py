"""Guard rails for Alembic migrations.

These run against the throwaway test database configured in conftest.py.
"""

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import engine

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _alembic_config() -> Config:
    return Config(str(ALEMBIC_INI))


def test_migrations_match_models() -> None:
    """`alembic upgrade head` must produce exactly the schema the models define.

    Fails if a model changed without a matching migration.
    """
    config = _alembic_config()
    command.upgrade(config, "head")
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(
                connection, opts={"compare_type": True}
            )
            diff = compare_metadata(context, Base.metadata)
        assert diff == [], f"Models and migrations are out of sync: {diff}"
    finally:
        command.downgrade(config, "base")
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))


def test_downgrade_removes_all_tables() -> None:
    config = _alembic_config()
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))

    assert inspect(engine).get_table_names() == []
