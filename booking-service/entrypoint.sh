#!/bin/bash
set -e

echo "Running protoc code generation..."
python -m grpc_tools.protoc \
    -I /proto \
    --python_out=/app/app/generated \
    --grpc_python_out=/app/app/generated \
    /proto/flight.proto

sed -i 's/import flight_pb2/from app.generated import flight_pb2/' /app/app/generated/flight_pb2_grpc.py

echo "Running OpenAPI model generation..."
datamodel-codegen \
    --input /app/openapi/booking.yaml \
    --output /app/app/generated/models.py \
    --output-model-type pydantic_v2.BaseModel \
    --input-file-type openapi \
    --use-standard-collections \
    --target-python-version 3.12 \
    --field-constraints \
    --use-annotated

echo "Waiting for database..."
while ! python -c "
import sqlalchemy, os
e = sqlalchemy.create_engine(os.environ['DATABASE_URL'])
e.connect().close()
" 2>/dev/null; do
    sleep 1
done
echo "Database is ready."

echo "Running migrations..."
cd /app && alembic upgrade head

echo "Starting Booking Service..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8080
