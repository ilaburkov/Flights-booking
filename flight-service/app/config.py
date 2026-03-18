import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://flight_user:flight_pass@flight-db:5432/flight_db",
)
GRPC_PORT = int(os.environ.get("GRPC_PORT", "50051"))
GRPC_API_KEY = os.environ.get("GRPC_API_KEY", "")
