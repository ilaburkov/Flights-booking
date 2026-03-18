import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

import grpc

from app.config import FLIGHT_SERVICE_URL, GRPC_API_KEY
from app.generated import flight_pb2, flight_pb2_grpc
from app.generated.models import FlightStatus
from app.schemas import FlightResponse

logger = logging.getLogger(__name__)


def _get_metadata() -> list[tuple[str, str]]:
    md = []
    if GRPC_API_KEY:
        md.append(("x-api-key", GRPC_API_KEY))
    return md


def _get_stub() -> flight_pb2_grpc.FlightServiceStub:
    channel = grpc.insecure_channel(FLIGHT_SERVICE_URL)
    return flight_pb2_grpc.FlightServiceStub(channel)


def _proto_ts_to_datetime(ts) -> datetime:
    return ts.ToDatetime().replace(tzinfo=timezone.utc)


_FLIGHT_STATUS_NAMES = {
    flight_pb2.SCHEDULED: FlightStatus.SCHEDULED,
    flight_pb2.DEPARTED: FlightStatus.DEPARTED,
    flight_pb2.CANCELLED: FlightStatus.CANCELLED,
    flight_pb2.COMPLETED: FlightStatus.COMPLETED,
}


def _flight_from_proto(f) -> FlightResponse:
    return FlightResponse(
        id=UUID(f.id),
        flight_number=f.flight_number,
        origin=f.origin,
        destination=f.destination,
        departure_time=_proto_ts_to_datetime(f.departure_time),
        arrival_time=_proto_ts_to_datetime(f.arrival_time),
        total_seats=f.total_seats,
        available_seats=f.available_seats,
        price=f.price,
        status=_FLIGHT_STATUS_NAMES.get(f.status, FlightStatus.SCHEDULED),
    )


def search_flights(
    origin: str, destination: str, date: Optional[str] = None,
) -> list[FlightResponse]:
    stub = _get_stub()
    request = flight_pb2.SearchFlightsRequest(
        origin=origin,
        destination=destination,
    )
    if date:
        request.date = date
    response = stub.SearchFlights(request, metadata=_get_metadata())
    return [_flight_from_proto(f) for f in response.flights]


def get_flight(flight_id: str) -> FlightResponse:
    stub = _get_stub()
    response = stub.GetFlight(
        flight_pb2.GetFlightRequest(id=flight_id),
        metadata=_get_metadata(),
    )
    return _flight_from_proto(response.flight)


def reserve_seats(flight_id: str, seat_count: int, booking_id: str):
    stub = _get_stub()
    response = stub.ReserveSeats(
        flight_pb2.ReserveSeatsRequest(
            flight_id=flight_id,
            seat_count=seat_count,
            booking_id=booking_id,
        ),
        metadata=_get_metadata(),
    )
    return response.reservation


def release_reservation(booking_id: str):
    stub = _get_stub()
    response = stub.ReleaseReservation(
        flight_pb2.ReleaseReservationRequest(booking_id=booking_id),
        metadata=_get_metadata(),
    )
    return response.reservation
