import uuid
import logging
from datetime import datetime, timezone

import grpc
from google.protobuf.timestamp_pb2 import Timestamp
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Flight, SeatReservation
from app.generated import flight_pb2, flight_pb2_grpc

logger = logging.getLogger(__name__)

STATUS_MAP = {
    "SCHEDULED": flight_pb2.SCHEDULED,
    "DEPARTED": flight_pb2.DEPARTED,
    "CANCELLED": flight_pb2.CANCELLED,
    "COMPLETED": flight_pb2.COMPLETED,
}

RESERVATION_STATUS_MAP = {
    "ACTIVE": flight_pb2.ACTIVE,
    "RELEASED": flight_pb2.RELEASED,
    "EXPIRED": flight_pb2.EXPIRED,
}


def _dt_to_timestamp(dt: datetime) -> Timestamp:
    ts = Timestamp()
    ts.FromDatetime(dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))
    return ts


def _flight_to_proto(f: Flight) -> flight_pb2.Flight:
    return flight_pb2.Flight(
        id=str(f.id),
        flight_number=f.flight_number,
        origin=f.origin,
        destination=f.destination,
        departure_time=_dt_to_timestamp(f.departure_time),
        arrival_time=_dt_to_timestamp(f.arrival_time),
        total_seats=f.total_seats,
        available_seats=f.available_seats,
        price=float(f.price),
        status=STATUS_MAP.get(f.status, flight_pb2.FLIGHT_STATUS_UNSPECIFIED),
    )


def _reservation_to_proto(r: SeatReservation) -> flight_pb2.SeatReservation:
    return flight_pb2.SeatReservation(
        id=str(r.id),
        flight_id=str(r.flight_id),
        booking_id=str(r.booking_id),
        seat_count=r.seat_count,
        status=RESERVATION_STATUS_MAP.get(r.status, flight_pb2.RESERVATION_STATUS_UNSPECIFIED),
        created_at=_dt_to_timestamp(r.created_at),
    )


class FlightServiceServicer(flight_pb2_grpc.FlightServiceServicer):
    def SearchFlights(self, request, context):
        with SessionLocal() as session:
            q = select(Flight).where(Flight.status == "SCHEDULED")

            if request.origin:
                q = q.where(Flight.origin == request.origin.upper())
            if request.destination:
                q = q.where(Flight.destination == request.destination.upper())

            if request.HasField("date"):
                from datetime import date as date_type
                try:
                    d = date_type.fromisoformat(request.date)
                except ValueError:
                    context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid date format, use YYYY-MM-DD")
                from sqlalchemy import cast, Date
                q = q.where(cast(Flight.departure_time, Date) == d)

            flights = session.execute(q).scalars().all()
            return flight_pb2.SearchFlightsResponse(
                flights=[_flight_to_proto(f) for f in flights],
            )

    def GetFlight(self, request, context):
        try:
            flight_id = uuid.UUID(request.id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid flight ID format")

        with SessionLocal() as session:
            flight = session.get(Flight, flight_id)
            if not flight:
                context.abort(grpc.StatusCode.NOT_FOUND, f"Flight {request.id} not found")
            return flight_pb2.GetFlightResponse(flight=_flight_to_proto(flight))

    def ReserveSeats(self, request, context):
        try:
            flight_id = uuid.UUID(request.flight_id)
            booking_id = uuid.UUID(request.booking_id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid UUID format")

        if request.seat_count <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "seat_count must be positive")

        with SessionLocal() as session:
            with session.begin():
                existing = session.execute(
                    select(SeatReservation).where(
                        SeatReservation.booking_id == booking_id,
                        SeatReservation.status == "ACTIVE",
                    )
                ).scalar_one_or_none()
                if existing:
                    return flight_pb2.ReserveSeatsResponse(
                        reservation=_reservation_to_proto(existing),
                    )

                flight = session.execute(
                    select(Flight).where(Flight.id == flight_id).with_for_update()
                ).scalar_one_or_none()

                if not flight:
                    context.abort(grpc.StatusCode.NOT_FOUND, f"Flight {request.flight_id} not found")

                if flight.status != "SCHEDULED":
                    context.abort(
                        grpc.StatusCode.FAILED_PRECONDITION,
                        f"Flight is {flight.status}, cannot reserve",
                    )

                if flight.available_seats < request.seat_count:
                    context.abort(
                        grpc.StatusCode.RESOURCE_EXHAUSTED,
                        f"Not enough seats: requested {request.seat_count}, available {flight.available_seats}",
                    )

                flight.available_seats -= request.seat_count

                reservation = SeatReservation(
                    flight_id=flight_id,
                    booking_id=booking_id,
                    seat_count=request.seat_count,
                    status="ACTIVE",
                    created_at=datetime.now(timezone.utc),
                )
                session.add(reservation)
                session.flush()

                return flight_pb2.ReserveSeatsResponse(
                    reservation=_reservation_to_proto(reservation),
                )

    def ReleaseReservation(self, request, context):
        try:
            booking_id = uuid.UUID(request.booking_id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid booking_id format")

        with SessionLocal() as session:
            with session.begin():
                reservation = session.execute(
                    select(SeatReservation).where(
                        SeatReservation.booking_id == booking_id,
                        SeatReservation.status == "ACTIVE",
                    ).with_for_update()
                ).scalar_one_or_none()

                if not reservation:
                    context.abort(
                        grpc.StatusCode.NOT_FOUND,
                        f"Active reservation for booking {request.booking_id} not found",
                    )

                flight = session.execute(
                    select(Flight).where(Flight.id == reservation.flight_id).with_for_update()
                ).scalar_one()

                flight.available_seats += reservation.seat_count
                reservation.status = "RELEASED"

                session.flush()

                return flight_pb2.ReleaseReservationResponse(
                    reservation=_reservation_to_proto(reservation),
                )
