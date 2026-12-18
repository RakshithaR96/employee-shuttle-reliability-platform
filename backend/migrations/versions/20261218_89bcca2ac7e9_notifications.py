"""notifications

Revision ID: 89bcca2ac7e9
Revises: 97b41c6ec1c3
Create Date: 2026-12-18 20:24:31.305611

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "89bcca2ac7e9"
down_revision: str | Sequence[str] | None = "97b41c6ec1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """In-app notifications for HR and route subscribers."""
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trip_id", sa.Integer(), nullable=False),
        sa.Column("trip_event_id", sa.Integer(), nullable=False),
        sa.Column("audience", sa.String(length=20), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employees.id"],
            name=op.f("fk_notifications_employee_id_employees"),
        ),
        sa.ForeignKeyConstraint(
            ["trip_event_id"],
            ["trip_events.id"],
            name=op.f("fk_notifications_trip_event_id_trip_events"),
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_notifications_trip_id_trips")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_notifications_audience"), ["audience"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_notifications_employee_id"), ["employee_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_notifications_trip_event_id"),
            ["trip_event_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_notifications_trip_id"), ["trip_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_notifications_trip_id"))
        batch_op.drop_index(batch_op.f("ix_notifications_trip_event_id"))
        batch_op.drop_index(batch_op.f("ix_notifications_employee_id"))
        batch_op.drop_index(batch_op.f("ix_notifications_audience"))

    op.drop_table("notifications")
