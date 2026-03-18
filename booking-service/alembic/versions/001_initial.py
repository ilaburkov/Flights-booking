"""Initial schema for Booking Service

Revision ID: 001
Revises:
Create Date: 2026-03-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, ENUM

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

booking_status = ENUM("CONFIRMED", "CANCELLED", name="booking_status", create_type=False)


def upgrade() -> None:
    op.execute("CREATE TYPE booking_status AS ENUM ('CONFIRMED','CANCELLED')")

    op.create_table(
        "bookings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("flight_id", UUID(as_uuid=True), nullable=False),
        sa.Column("passenger_name", sa.String(200), nullable=False),
        sa.Column("passenger_email", sa.String(200), nullable=False),
        sa.Column("seat_count", sa.Integer, nullable=False),
        sa.Column("total_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", booking_status, nullable=False, server_default="CONFIRMED"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("seat_count > 0", name="ck_booking_seat_count_positive"),
        sa.CheckConstraint("total_price > 0", name="ck_booking_total_price_positive"),
    )
    op.create_index("ix_bookings_user_id", "bookings", ["user_id"])


def downgrade() -> None:
    op.drop_table("bookings")
    op.execute("DROP TYPE IF EXISTS booking_status")
