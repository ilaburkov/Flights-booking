import grpc
import logging

logger = logging.getLogger(__name__)


class _AbortHandler(grpc.GenericRpcHandler):
    """Returns UNAUTHENTICATED for every call."""

    def service(self, handler_call_details):
        def _abort(request, context):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid or missing API key")

        return grpc.unary_unary_rpc_method_handler(_abort)


class ApiKeyInterceptor(grpc.ServerInterceptor):
    def __init__(self, api_key: str):
        self._api_key = api_key
        self._abort_handler = _AbortHandler()

    def intercept_service(self, continuation, handler_call_details):
        metadata = dict(handler_call_details.invocation_metadata)
        token = metadata.get("x-api-key", "")

        if token != self._api_key:
            logger.warning("UNAUTHENTICATED request from %s", handler_call_details.method)
            return self._abort_handler.service(handler_call_details)

        return continuation(handler_call_details)
