"""Initial schema for Flight Service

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

flight_status = ENUM(
    "SCHEDULED", "DEPARTED", "CANCELLED", "COMPLETED",
    name="flight_status", create_type=False,
)
reservation_status = ENUM(
    "ACTIVE", "RELEASED", "EXPIRED",
    name="reservation_status", create_type=False,
)


def upgrade() -> None:
    op.execute("CREATE TYPE flight_status AS ENUM ('SCHEDULED','DEPARTED','CANCELLED','COMPLETED')")
    op.execute("CREATE TYPE reservation_status AS ENUM ('ACTIVE','RELEASED','EXPIRED')")

    op.create_table(
        "flights",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("flight_number", sa.String(10), nullable=False),
        sa.Column("origin", sa.String(3), nullable=False),
        sa.Column("destination", sa.String(3), nullable=False),
        sa.Column("departure_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("arrival_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_seats", sa.Integer, nullable=False),
        sa.Column("available_seats", sa.Integer, nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("status", flight_status, nullable=False, server_default="SCHEDULED"),
        sa.CheckConstraint("total_seats > 0", name="ck_total_seats_positive"),
        sa.CheckConstraint("available_seats >= 0", name="ck_available_seats_non_negative"),
        sa.CheckConstraint("price > 0", name="ck_price_positive"),
    )
    op.create_index(
        "ix_flights_origin_dest_dep",
        "flights",
        ["origin", "destination", "departure_time"],
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_flight_number_date "
        "ON flights (flight_number, (CAST(departure_time AT TIME ZONE 'UTC' AS date)))"
    )

    op.create_table(
        "seat_reservations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("flight_id", UUID(as_uuid=True), sa.ForeignKey("flights.id"), nullable=False),
        sa.Column("booking_id", UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("seat_count", sa.Integer, nullable=False),
        sa.Column("status", reservation_status, nullable=False, server_default="ACTIVE"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("seat_count > 0", name="ck_seat_count_positive"),
    )


def downgrade() -> None:
    op.drop_table("seat_reservations")
    op.drop_table("flights")
    op.execute("DROP TYPE IF EXISTS reservation_status")
    op.execute("DROP TYPE IF EXISTS flight_status")
