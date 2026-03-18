import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Enum, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

booking_status_enum = Enum("CONFIRMED", "CANCELLED", name="booking_status")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    flight_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    passenger_name: Mapped[str] = mapped_column(String(200), nullable=False)
    passenger_email: Mapped[str] = mapped_column(String(200), nullable=False)
    seat_count: Mapped[int] = mapped_column(nullable=False)
    total_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        booking_status_enum, nullable=False, server_default="CONFIRMED",
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint("seat_count > 0", name="ck_booking_seat_count_positive"),
        CheckConstraint("total_price > 0", name="ck_booking_total_price_positive"),
    )
