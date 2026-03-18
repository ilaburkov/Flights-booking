import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://booking_user:booking_pass@booking-db:5432/booking_db",
)
FLIGHT_SERVICE_URL = os.environ.get("FLIGHT_SERVICE_URL", "flight-service:50051")
GRPC_API_KEY = os.environ.get("GRPC_API_KEY", "")
