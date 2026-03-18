import logging
from concurrent import futures

import grpc

from app.config import GRPC_PORT, GRPC_API_KEY
from app.auth import ApiKeyInterceptor
from app.generated import flight_pb2_grpc
from app.service import FlightServiceServicer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def serve():
    interceptors = []
    if GRPC_API_KEY:
        interceptors.append(ApiKeyInterceptor(GRPC_API_KEY))
        logger.info("API key authentication enabled")

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=interceptors,
    )
    flight_pb2_grpc.add_FlightServiceServicer_to_server(
        FlightServiceServicer(), server,
    )
    server.add_insecure_port(f"[::]:{GRPC_PORT}")
    logger.info("Flight Service starting on port %s", GRPC_PORT)
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
