"""trip service date and uniqueness

Revision ID: 0f67545692e1
Revises: 0247ae22b364
Create Date: 2026-11-28 19:13:42.448658

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0f67545692e1"
down_revision: str | Sequence[str] | None = "0247ae22b364"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """service_date becomes a plain DATE; one trip per schedule per day."""
    # batch_alter_table keeps this working on SQLite (tests, local dev);
    # on PostgreSQL it runs as normal ALTER statements.
    with op.batch_alter_table("trips") as batch_op:
        batch_op.alter_column(
            "service_date",
            existing_type=postgresql.TIMESTAMP(timezone=True),
            type_=sa.Date(),
            existing_nullable=False,
            postgresql_using="service_date::date",
        )
        batch_op.create_unique_constraint(
            batch_op.f("uq_trips_schedule_id_service_date"),
            ["schedule_id", "service_date"],
        )


def downgrade() -> None:
    with op.batch_alter_table("trips") as batch_op:
        batch_op.drop_constraint(
            batch_op.f("uq_trips_schedule_id_service_date"), type_="unique"
        )
        batch_op.alter_column(
            "service_date",
            existing_type=sa.Date(),
            type_=postgresql.TIMESTAMP(timezone=True),
            existing_nullable=False,
            postgresql_using="service_date::timestamptz",
        )
