import uuid
import logging
from typing import Optional

import grpc
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Booking
from app import grpc_client
from app.schemas import BookingCreate, BookingResponse, FlightResponse

logger = logging.getLogger(__name__)
router = APIRouter()


def _grpc_to_http(e: grpc.RpcError) -> HTTPException:
    code = e.code()
    detail = e.details()
    mapping = {
        grpc.StatusCode.NOT_FOUND: 404,
        grpc.StatusCode.INVALID_ARGUMENT: 400,
        grpc.StatusCode.RESOURCE_EXHAUSTED: 409,
        grpc.StatusCode.FAILED_PRECONDITION: 409,
        grpc.StatusCode.UNAUTHENTICATED: 503,
        grpc.StatusCode.UNAVAILABLE: 503,
    }
    return HTTPException(status_code=mapping.get(code, 500), detail=detail)


@router.get("/flights", response_model=list[FlightResponse])
def search_flights(
    origin: str = Query(..., min_length=3, max_length=3),
    destination: str = Query(..., min_length=3, max_length=3),
    date: Optional[str] = Query(None),
):
    try:
        return grpc_client.search_flights(origin, destination, date)
    except grpc.RpcError as e:
        raise _grpc_to_http(e)


@router.get("/flights/{flight_id}", response_model=FlightResponse)
def get_flight(flight_id: str):
    try:
        return grpc_client.get_flight(flight_id)
    except grpc.RpcError as e:
        raise _grpc_to_http(e)


@router.post("/bookings", response_model=BookingResponse, status_code=201)
def create_booking(body: BookingCreate, db: Session = Depends(get_db)):
    booking_id = uuid.uuid4()

    try:
        flight = grpc_client.get_flight(str(body.flight_id))
    except grpc.RpcError as e:
        raise _grpc_to_http(e)

    try:
        grpc_client.reserve_seats(
            flight_id=str(body.flight_id),
            seat_count=body.seat_count,
            booking_id=str(booking_id),
        )
    except grpc.RpcError as e:
        raise _grpc_to_http(e)

    total_price = body.seat_count * flight.price

    booking = Booking(
        id=booking_id,
        user_id=body.user_id,
        flight_id=body.flight_id,
        passenger_name=body.passenger_name,
        passenger_email=body.passenger_email,
        seat_count=body.seat_count,
        total_price=total_price,
        status="CONFIRMED",
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return BookingResponse.model_validate(booking)


@router.get("/bookings/{booking_id}", response_model=BookingResponse)
def get_booking(booking_id: uuid.UUID, db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return BookingResponse.model_validate(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking(booking_id: uuid.UUID, db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.status != "CONFIRMED":
        raise HTTPException(status_code=409, detail="Booking is not in CONFIRMED status")

    try:
        grpc_client.release_reservation(str(booking_id))
    except grpc.RpcError as e:
        raise _grpc_to_http(e)

    booking.status = "CANCELLED"
    db.commit()
    db.refresh(booking)
    return BookingResponse.model_validate(booking)


@router.get("/bookings", response_model=list[BookingResponse])
def list_bookings(user_id: uuid.UUID = Query(...), db: Session = Depends(get_db)):
    result = db.execute(
        select(Booking).where(Booking.user_id == user_id)
    ).scalars().all()
    return [BookingResponse.model_validate(b) for b in result]
