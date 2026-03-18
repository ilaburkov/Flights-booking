import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

flight_status_enum = Enum(
    "SCHEDULED", "DEPARTED", "CANCELLED", "COMPLETED",
    name="flight_status",
)

reservation_status_enum = Enum(
    "ACTIVE", "RELEASED", "EXPIRED",
    name="reservation_status",
)


class Flight(Base):
    __tablename__ = "flights"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    flight_number: Mapped[str] = mapped_column(String(10), nullable=False)
    origin: Mapped[str] = mapped_column(String(3), nullable=False)
    destination: Mapped[str] = mapped_column(String(3), nullable=False)
    departure_time: Mapped[datetime] = mapped_column(nullable=False)
    arrival_time: Mapped[datetime] = mapped_column(nullable=False)
    total_seats: Mapped[int] = mapped_column(nullable=False)
    available_seats: Mapped[int] = mapped_column(nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        flight_status_enum, nullable=False, server_default="SCHEDULED",
    )

    reservations = relationship("SeatReservation", back_populates="flight")

    __table_args__ = (
        CheckConstraint("total_seats > 0", name="ck_total_seats_positive"),
        CheckConstraint("available_seats >= 0", name="ck_available_seats_non_negative"),
        CheckConstraint("price > 0", name="ck_price_positive"),
        Index("ix_flights_origin_dest_dep", "origin", "destination", "departure_time"),
    )


class SeatReservation(Base):
    __tablename__ = "seat_reservations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id"), nullable=False,
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, unique=True,
    )
    seat_count: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(
        reservation_status_enum, nullable=False, server_default="ACTIVE",
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(timezone.utc),
    )

    flight = relationship("Flight", back_populates="reservations")

    __table_args__ = (
        CheckConstraint("seat_count > 0", name="ck_seat_count_positive"),
    )
