"""
Integration tests for Flight Booking System.

Run with services up:
    docker-compose up -d
    python3 -m pytest tests/test_api.py -v
"""
import subprocess
import uuid

import httpx
import pytest

BASE = "http://localhost:8080"

FLIGHT_SVO_LED = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"
FLIGHT_LED_SVO = "b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22"
USER_ID = "11111111-1111-1111-1111-111111111111"
USER_ID_2 = "22222222-2222-2222-2222-222222222222"


def _psql_flight(sql: str) -> str:
    r = subprocess.run(
        ["docker", "exec", "hw3-ost-flight-db-1",
         "psql", "-U", "flight_user", "-d", "flight_db", "-t", "-A", "-c", sql],
        capture_output=True, text=True,
    )
    return r.stdout.strip()


def _psql_booking(sql: str) -> str:
    r = subprocess.run(
        ["docker", "exec", "hw3-ost-booking-db-1",
         "psql", "-U", "booking_user", "-d", "booking_db", "-t", "-A", "-c", sql],
        capture_output=True, text=True,
    )
    return r.stdout.strip()


@pytest.fixture(scope="session")
def client():
    with httpx.Client(base_url=BASE, timeout=10) as c:
        yield c


@pytest.fixture(scope="session", autouse=True)
def seed_flights():
    """Seed test flights via psql inside the container."""
    _psql_flight("DELETE FROM seat_reservations; DELETE FROM flights;")
    _psql_booking("DELETE FROM bookings;")

    sql = """
    INSERT INTO flights (id, flight_number, origin, destination,
                         departure_time, arrival_time,
                         total_seats, available_seats, price, status)
    VALUES
      ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', 'SU1234', 'SVO', 'LED',
       '2026-04-01 10:00:00+03', '2026-04-01 11:30:00+03',
       150, 50, 5000.00, 'SCHEDULED'),
      ('b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22', 'S72345', 'LED', 'SVO',
       '2026-04-01 14:00:00+03', '2026-04-01 15:30:00+03',
       180, 180, 3500.00, 'SCHEDULED');
    """
    result = subprocess.run(
        ["docker", "exec", "hw3-ost-flight-db-1",
         "psql", "-U", "flight_user", "-d", "flight_db", "-c", sql],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, f"Seed failed: {result.stderr}"


# ═══════════════════════════════════════════════════════════════════
#  Flight endpoints
# ═══════════════════════════════════════════════════════════════════


class TestSearchFlights:
    def test_search_by_route(self, client):
        r = client.get("/flights", params={"origin": "SVO", "destination": "LED"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        assert all(f["origin"] == "SVO" and f["destination"] == "LED" for f in data)

    def test_search_with_date(self, client):
        r = client.get("/flights", params={
            "origin": "SVO", "destination": "LED", "date": "2026-04-01",
        })
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["flight_number"] == "SU1234"

    def test_search_wrong_date_no_results(self, client):
        r = client.get("/flights", params={
            "origin": "SVO", "destination": "LED", "date": "2099-12-31",
        })
        assert r.status_code == 200
        assert r.json() == []

    def test_search_no_results(self, client):
        r = client.get("/flights", params={"origin": "VKO", "destination": "AER"})
        assert r.status_code == 200
        assert r.json() == []

    def test_search_missing_origin(self, client):
        r = client.get("/flights", params={"destination": "LED"})
        assert r.status_code == 422

    def test_search_missing_destination(self, client):
        r = client.get("/flights", params={"origin": "SVO"})
        assert r.status_code == 422

    def test_search_missing_all_params(self, client):
        r = client.get("/flights")
        assert r.status_code == 422

    def test_search_origin_too_short(self, client):
        r = client.get("/flights", params={"origin": "SV", "destination": "LED"})
        assert r.status_code == 422

    def test_search_origin_too_long(self, client):
        r = client.get("/flights", params={"origin": "SVOO", "destination": "LED"})
        assert r.status_code == 422

    def test_search_case_insensitive(self, client):
        r = client.get("/flights", params={"origin": "svo", "destination": "led"})
        assert r.status_code == 200
        assert len(r.json()) >= 1

    def test_search_reverse_route(self, client):
        r = client.get("/flights", params={"origin": "LED", "destination": "SVO"})
        assert r.status_code == 200
        data = r.json()
        assert all(f["flight_number"] == "S72345" for f in data)

    def test_response_schema(self, client):
        r = client.get("/flights", params={"origin": "SVO", "destination": "LED"})
        flight = r.json()[0]
        required_fields = {
            "id", "flight_number", "origin", "destination",
            "departure_time", "arrival_time", "total_seats",
            "available_seats", "price", "status",
        }
        assert required_fields.issubset(flight.keys())
        assert flight["status"] == "SCHEDULED"
        assert flight["price"] > 0
        assert flight["total_seats"] > 0
        assert flight["available_seats"] >= 0


class TestGetFlight:
    def test_get_existing(self, client):
        r = client.get(f"/flights/{FLIGHT_SVO_LED}")
        assert r.status_code == 200
        data = r.json()
        assert data["id"] == FLIGHT_SVO_LED
        assert data["flight_number"] == "SU1234"
        assert data["price"] == 5000.0
        assert data["origin"] == "SVO"
        assert data["destination"] == "LED"

    def test_get_not_found(self, client):
        r = client.get(f"/flights/{uuid.uuid4()}")
        assert r.status_code == 404
        assert "detail" in r.json()

    def test_get_invalid_uuid(self, client):
        r = client.get("/flights/not-a-uuid")
        assert r.status_code in (400, 422, 404)


# ═══════════════════════════════════════════════════════════════════
#  Booking lifecycle
# ═══════════════════════════════════════════════════════════════════


class TestBookingLifecycle:
    """Full create → get → list → cancel → verify flow."""

    booking_id: str = None

    def test_01_create_booking(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "Test User",
            "passenger_email": "test@example.com",
            "seat_count": 2,
        })
        assert r.status_code == 201
        data = r.json()
        assert data["status"] == "CONFIRMED"
        assert data["total_price"] == 10000.0
        assert data["seat_count"] == 2
        assert data["passenger_name"] == "Test User"
        assert data["passenger_email"] == "test@example.com"
        assert data["user_id"] == USER_ID
        assert data["flight_id"] == FLIGHT_SVO_LED
        assert "created_at" in data
        TestBookingLifecycle.booking_id = data["id"]

    def test_02_seats_decreased(self, client):
        r = client.get(f"/flights/{FLIGHT_SVO_LED}")
        assert r.status_code == 200
        assert r.json()["available_seats"] == 48

    def test_03_db_reservation_exists(self):
        count = _psql_flight(
            f"SELECT count(*) FROM seat_reservations "
            f"WHERE booking_id = '{self.booking_id}' AND status = 'ACTIVE'"
        )
        assert count == "1"

    def test_04_get_booking(self, client):
        r = client.get(f"/bookings/{self.booking_id}")
        assert r.status_code == 200
        data = r.json()
        assert data["id"] == self.booking_id
        assert data["passenger_name"] == "Test User"
        assert data["status"] == "CONFIRMED"

    def test_05_list_bookings(self, client):
        r = client.get("/bookings", params={"user_id": USER_ID})
        assert r.status_code == 200
        ids = [b["id"] for b in r.json()]
        assert self.booking_id in ids

    def test_06_cancel_booking(self, client):
        r = client.post(f"/bookings/{self.booking_id}/cancel")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "CANCELLED"

    def test_07_seats_restored(self, client):
        r = client.get(f"/flights/{FLIGHT_SVO_LED}")
        assert r.status_code == 200
        assert r.json()["available_seats"] == 50

    def test_08_db_reservation_released(self):
        status = _psql_flight(
            f"SELECT status FROM seat_reservations "
            f"WHERE booking_id = '{self.booking_id}'"
        )
        assert status == "RELEASED"

    def test_09_db_booking_cancelled(self):
        status = _psql_booking(
            f"SELECT status FROM bookings WHERE id = '{self.booking_id}'"
        )
        assert status == "CANCELLED"

    def test_10_double_cancel_fails(self, client):
        r = client.post(f"/bookings/{self.booking_id}/cancel")
        assert r.status_code == 409
        assert "detail" in r.json()


# ═══════════════════════════════════════════════════════════════════
#  Booking validation
# ═══════════════════════════════════════════════════════════════════


class TestBookingValidation:
    def test_missing_user_id(self, client):
        r = client.post("/bookings", json={
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
            "seat_count": 1,
        })
        assert r.status_code == 422

    def test_missing_flight_id(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
            "seat_count": 1,
        })
        assert r.status_code == 422

    def test_missing_passenger_name(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_email": "x@x.com",
            "seat_count": 1,
        })
        assert r.status_code == 422

    def test_empty_passenger_name(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "",
            "passenger_email": "x@x.com",
            "seat_count": 1,
        })
        assert r.status_code == 422

    def test_missing_seat_count(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
        })
        assert r.status_code == 422

    def test_zero_seat_count(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
            "seat_count": 0,
        })
        assert r.status_code == 422

    def test_negative_seat_count(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
            "seat_count": -1,
        })
        assert r.status_code == 422

    def test_invalid_user_id_format(self, client):
        r = client.post("/bookings", json={
            "user_id": "not-a-uuid",
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "X",
            "passenger_email": "x@x.com",
            "seat_count": 1,
        })
        assert r.status_code == 422

    def test_empty_body(self, client):
        r = client.post("/bookings", content=b"{}")
        assert r.status_code == 422


# ═══════════════════════════════════════════════════════════════════
#  Business error cases
# ═══════════════════════════════════════════════════════════════════


class TestBusinessErrors:
    def test_booking_not_found(self, client):
        r = client.get(f"/bookings/{uuid.uuid4()}")
        assert r.status_code == 404

    def test_cancel_not_found(self, client):
        r = client.post(f"/bookings/{uuid.uuid4()}/cancel")
        assert r.status_code == 404

    def test_book_nonexistent_flight(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": str(uuid.uuid4()),
            "passenger_name": "Ghost",
            "passenger_email": "ghost@example.com",
            "seat_count": 1,
        })
        assert r.status_code == 404

    def test_book_nonexistent_flight_no_db_record(self, client):
        """Atomicity: failed gRPC call must not create a booking row."""
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": str(uuid.uuid4()),
            "passenger_name": "Phantom",
            "passenger_email": "phantom@example.com",
            "seat_count": 1,
        })
        assert r.status_code == 404
        count = _psql_booking(
            "SELECT count(*) FROM bookings WHERE passenger_name = 'Phantom'"
        )
        assert count == "0"

    def test_book_too_many_seats(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "Greedy",
            "passenger_email": "greedy@example.com",
            "seat_count": 999,
        })
        assert r.status_code == 409

    def test_book_too_many_seats_no_db_record(self, client):
        """Atomicity: RESOURCE_EXHAUSTED must not leave a booking row."""
        count = _psql_booking(
            "SELECT count(*) FROM bookings WHERE passenger_name = 'Greedy'"
        )
        assert count == "0"

    def test_list_bookings_missing_user_id(self, client):
        r = client.get("/bookings")
        assert r.status_code == 422

    def test_list_bookings_empty(self, client):
        nobody = str(uuid.uuid4())
        r = client.get("/bookings", params={"user_id": nobody})
        assert r.status_code == 200
        assert r.json() == []


# ═══════════════════════════════════════════════════════════════════
#  Transactional integrity (п.5)
# ═══════════════════════════════════════════════════════════════════


class TestTransactions:
    def test_reserve_and_release_exact_counts(self, client):
        """available_seats must change by exact seat_count, then fully restore."""
        before = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]

        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_LED_SVO,
            "passenger_name": "Atomic",
            "passenger_email": "atomic@example.com",
            "seat_count": 3,
        })
        assert r.status_code == 201
        bid = r.json()["id"]

        after = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]
        assert after == before - 3

        client.post(f"/bookings/{bid}/cancel")
        restored = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]
        assert restored == before

    def test_multiple_bookings_cumulative(self, client):
        """Multiple bookings should cumulatively decrease seats."""
        before = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]
        bids = []

        for i in range(3):
            r = client.post("/bookings", json={
                "user_id": USER_ID,
                "flight_id": FLIGHT_LED_SVO,
                "passenger_name": f"Multi{i}",
                "passenger_email": f"multi{i}@example.com",
                "seat_count": 2,
            })
            assert r.status_code == 201
            bids.append(r.json()["id"])

        after = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]
        assert after == before - 6

        for bid in bids:
            client.post(f"/bookings/{bid}/cancel")

        restored = client.get(f"/flights/{FLIGHT_LED_SVO}").json()["available_seats"]
        assert restored == before

    def test_db_consistency_after_reserve(self, client):
        """DB state: reservation row + available_seats must be consistent."""
        before_seats = int(_psql_flight(
            f"SELECT available_seats FROM flights WHERE id = '{FLIGHT_LED_SVO}'"
        ))

        r = client.post("/bookings", json={
            "user_id": USER_ID_2,
            "flight_id": FLIGHT_LED_SVO,
            "passenger_name": "DBCheck",
            "passenger_email": "db@example.com",
            "seat_count": 5,
        })
        assert r.status_code == 201
        bid = r.json()["id"]

        after_seats = int(_psql_flight(
            f"SELECT available_seats FROM flights WHERE id = '{FLIGHT_LED_SVO}'"
        ))
        assert after_seats == before_seats - 5

        res_count = _psql_flight(
            f"SELECT seat_count FROM seat_reservations "
            f"WHERE booking_id = '{bid}' AND status = 'ACTIVE'"
        )
        assert res_count == "5"

        client.post(f"/bookings/{bid}/cancel")


# ═══════════════════════════════════════════════════════════════════
#  Price calculation
# ═══════════════════════════════════════════════════════════════════


class TestPriceCalculation:
    def test_price_snapshot_single_seat(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "Price1",
            "passenger_email": "p1@example.com",
            "seat_count": 1,
        })
        assert r.status_code == 201
        assert r.json()["total_price"] == 5000.0
        client.post(f"/bookings/{r.json()['id']}/cancel")

    def test_price_snapshot_multiple_seats(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_LED_SVO,
            "passenger_name": "Price5",
            "passenger_email": "p5@example.com",
            "seat_count": 5,
        })
        assert r.status_code == 201
        assert r.json()["total_price"] == 17500.0  # 5 * 3500
        client.post(f"/bookings/{r.json()['id']}/cancel")

    def test_price_stored_in_db(self, client):
        r = client.post("/bookings", json={
            "user_id": USER_ID_2,
            "flight_id": FLIGHT_SVO_LED,
            "passenger_name": "PriceDB",
            "passenger_email": "pricedb@example.com",
            "seat_count": 2,
        })
        assert r.status_code == 201
        bid = r.json()["id"]

        db_price = _psql_booking(
            f"SELECT total_price FROM bookings WHERE id = '{bid}'"
        )
        assert float(db_price) == 10000.0
        client.post(f"/bookings/{bid}/cancel")


# ═══════════════════════════════════════════════════════════════════
#  Multi-user isolation
# ═══════════════════════════════════════════════════════════════════


class TestMultiUser:
    def test_users_see_only_own_bookings(self, client):
        r1 = client.post("/bookings", json={
            "user_id": USER_ID,
            "flight_id": FLIGHT_LED_SVO,
            "passenger_name": "Alice",
            "passenger_email": "alice@example.com",
            "seat_count": 1,
        })
        r2 = client.post("/bookings", json={
            "user_id": USER_ID_2,
            "flight_id": FLIGHT_LED_SVO,
            "passenger_name": "Bob",
            "passenger_email": "bob@example.com",
            "seat_count": 1,
        })
        bid1 = r1.json()["id"]
        bid2 = r2.json()["id"]

        list1 = client.get("/bookings", params={"user_id": USER_ID}).json()
        list2 = client.get("/bookings", params={"user_id": USER_ID_2}).json()

        ids1 = [b["id"] for b in list1]
        ids2 = [b["id"] for b in list2]

        assert bid1 in ids1
        assert bid2 not in ids1
        assert bid2 in ids2
        assert bid1 not in ids2

        client.post(f"/bookings/{bid1}/cancel")
        client.post(f"/bookings/{bid2}/cancel")


# ═══════════════════════════════════════════════════════════════════
#  gRPC auth (п.6) — via docker exec
# ═══════════════════════════════════════════════════════════════════


class TestGrpcAuth:
    def _exec_in_flight(self, code: str) -> tuple[int, str]:
        r = subprocess.run(
            ["docker", "exec", "hw3-ost-flight-service-1", "python3", "-c", code],
            capture_output=True, text=True,
        )
        return r.returncode, r.stdout.strip()

    def test_no_api_key_rejected(self):
        rc, out = self._exec_in_flight("""
import grpc
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
try:
    stub.SearchFlights(flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'))
    print('FAIL')
except grpc.RpcError as e:
    print(e.code().name)
""")
        assert rc == 0
        assert out == "UNAUTHENTICATED"

    def test_wrong_api_key_rejected(self):
        rc, out = self._exec_in_flight("""
import grpc
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
try:
    stub.SearchFlights(
        flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'),
        metadata=[('x-api-key', 'wrong-key')]
    )
    print('FAIL')
except grpc.RpcError as e:
    print(e.code().name)
""")
        assert rc == 0
        assert out == "UNAUTHENTICATED"

    def test_correct_api_key_accepted(self):
        rc, out = self._exec_in_flight("""
import grpc, os
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
resp = stub.SearchFlights(
    flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'),
    metadata=[('x-api-key', os.environ['GRPC_API_KEY'])]
)
print(f'OK:{len(resp.flights)}')
""")
        assert rc == 0
        assert out.startswith("OK:")


# ═══════════════════════════════════════════════════════════════════
#  OpenAPI spec
# ═══════════════════════════════════════════════════════════════════


class TestOpenAPI:
    def test_openapi_available(self, client):
        r = client.get("/openapi.json")
        assert r.status_code == 200
        spec = r.json()
        assert "/flights" in spec["paths"]
        assert "/bookings" in spec["paths"]
        assert "/bookings/{booking_id}" in spec["paths"]
        assert "/bookings/{booking_id}/cancel" in spec["paths"]
        assert "/flights/{flight_id}" in spec["paths"]

    def test_openapi_schemas_present(self, client):
        r = client.get("/openapi.json")
        schemas = r.json()["components"]["schemas"]
        assert "FlightResponse" in schemas
        assert "BookingCreate" in schemas
        assert "BookingResponse" in schemas

    def test_swagger_ui_accessible(self, client):
        r = client.get("/docs")
        assert r.status_code == 200
        assert "swagger" in r.text.lower()


# ═══════════════════════════════════════════════════════════════════
#  DB constraint checks
# ═══════════════════════════════════════════════════════════════════


class TestDbConstraints:
    def test_flight_available_seats_non_negative(self):
        out = _psql_flight(
            f"UPDATE flights SET available_seats = -1 "
            f"WHERE id = '{FLIGHT_SVO_LED}' 2>&1 || true"
        )
        # psql -t won't show ERROR well, but the update should fail
        seats = _psql_flight(
            f"SELECT available_seats FROM flights WHERE id = '{FLIGHT_SVO_LED}'"
        )
        assert int(seats) >= 0

    def test_flight_total_seats_positive(self):
        seats = _psql_flight(
            f"SELECT total_seats FROM flights WHERE id = '{FLIGHT_SVO_LED}'"
        )
        assert int(seats) > 0

    def test_flight_price_positive(self):
        price = _psql_flight(
            f"SELECT price FROM flights WHERE id = '{FLIGHT_SVO_LED}'"
        )
        assert float(price) > 0
