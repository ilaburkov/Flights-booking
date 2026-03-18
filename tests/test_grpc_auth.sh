#!/bin/bash
# Test gRPC API Key authentication (п.6)
# Requires: grpcurl (brew install grpcurl)
set -euo pipefail

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

pass() { echo -e "${GREEN}PASS${NC}: $1"; }
fail() { echo -e "${RED}FAIL${NC}: $1"; exit 1; }

FLIGHT_SERVICE="localhost:50051"

echo "=== gRPC Auth Tests ==="
echo ""

# We need the proto path for grpcurl. It runs from the host, so we use local proto.
PROTO_PATH="$(cd "$(dirname "$0")/.." && pwd)/proto"

# Test 1: No API key → UNAUTHENTICATED
echo "Test 1: Request without API key should return UNAUTHENTICATED"
if docker exec hw3-ost-flight-service-1 python3 -c "
import grpc
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
try:
    stub.SearchFlights(flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'))
    print('ERROR: should have failed')
    exit(1)
except grpc.RpcError as e:
    if e.code() == grpc.StatusCode.UNAUTHENTICATED:
        print('OK')
    else:
        print(f'WRONG CODE: {e.code()}')
        exit(1)
"; then
    pass "No API key → UNAUTHENTICATED"
else
    fail "No API key test"
fi

# Test 2: Wrong API key → UNAUTHENTICATED
echo "Test 2: Request with wrong API key should return UNAUTHENTICATED"
if docker exec hw3-ost-flight-service-1 python3 -c "
import grpc
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
try:
    stub.SearchFlights(
        flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'),
        metadata=[('x-api-key', 'wrong-key')],
    )
    print('ERROR: should have failed')
    exit(1)
except grpc.RpcError as e:
    if e.code() == grpc.StatusCode.UNAUTHENTICATED:
        print('OK')
    else:
        print(f'WRONG CODE: {e.code()}')
        exit(1)
"; then
    pass "Wrong API key → UNAUTHENTICATED"
else
    fail "Wrong API key test"
fi

# Test 3: Correct API key → success
echo "Test 3: Request with correct API key should succeed"
if docker exec hw3-ost-flight-service-1 python3 -c "
import grpc, os
from app.generated import flight_pb2, flight_pb2_grpc
ch = grpc.insecure_channel('localhost:50051')
stub = flight_pb2_grpc.FlightServiceStub(ch)
key = os.environ['GRPC_API_KEY']
resp = stub.SearchFlights(
    flight_pb2.SearchFlightsRequest(origin='SVO', destination='LED'),
    metadata=[('x-api-key', key)],
)
print(f'OK: got {len(resp.flights)} flights')
"; then
    pass "Correct API key → success"
else
    fail "Correct API key test"
fi

echo ""
echo "=== All gRPC auth tests passed ==="
