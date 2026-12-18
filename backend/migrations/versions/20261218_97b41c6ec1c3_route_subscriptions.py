"""route subscriptions

Revision ID: 97b41c6ec1c3
Revises: 0f67545692e1
Create Date: 2026-12-18 20:22:54.778905

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "97b41c6ec1c3"
down_revision: str | Sequence[str] | None = "0f67545692e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Employees subscribe to the routes they ride."""
    op.create_table(
        "route_subscriptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("route_id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employees.id"],
            name=op.f("fk_route_subscriptions_employee_id_employees"),
        ),
        sa.ForeignKeyConstraint(
            ["route_id"],
            ["routes.id"],
            name=op.f("fk_route_subscriptions_route_id_routes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_route_subscriptions")),
        sa.UniqueConstraint(
            "route_id",
            "employee_id",
            name=op.f("uq_route_subscriptions_route_id_employee_id"),
        ),
    )
    with op.batch_alter_table("route_subscriptions", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_route_subscriptions_employee_id"),
            ["employee_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_route_subscriptions_route_id"), ["route_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("route_subscriptions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_route_subscriptions_route_id"))
        batch_op.drop_index(batch_op.f("ix_route_subscriptions_employee_id"))

    op.drop_table("route_subscriptions")
