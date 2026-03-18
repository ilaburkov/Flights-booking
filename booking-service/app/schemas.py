"""
Re-exports generated OpenAPI models with ORM adaptations.

Models are generated from openapi/booking.yaml via datamodel-codegen.
See Makefile `generate` target or entrypoint.sh.
"""
from app.generated.models import (
    BookingCreate,
    BookingResponse as _BookingResponse,
    BookingStatus,
    ErrorResponse,
    FlightResponse,
    FlightStatus,
)


class BookingResponse(_BookingResponse):
    """BookingResponse with SQLAlchemy ORM support."""

    model_config = {"from_attributes": True}


__all__ = [
    "BookingCreate",
    "BookingResponse",
    "BookingStatus",
    "ErrorResponse",
    "FlightResponse",
    "FlightStatus",
]
