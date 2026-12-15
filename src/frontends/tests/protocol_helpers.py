"""Exercise a production handler with a caller-owned rollback transaction."""

from core.contracts.gateway import Request
from core.contracts.listeners import ENDPOINTS


def in_session(handler_type, request_type):
    def run(db, request):
        packet = request_type.model_validate(request, from_attributes=True)
        if isinstance(request, Request):
            # Supply metadata ordinarily set by the frontend socket.
            module = ENDPOINTS[packet.listener].module
            for name, spec in ENDPOINTS.items():
                if spec.module != module:
                    continue
                if request.method == "UDP" and spec.transport != "udp":
                    continue
                if request.method in (
                    "OPEN",
                    "TCP",
                    "TICK",
                    "CLOSE",
                ) and spec.transport in ("udp", "http"):
                    continue
                if (
                    request.method
                    in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
                    and spec.transport != "http"
                ):
                    continue
                if spec.transport != "http" and request.path not in ("/", spec.path):
                    continue
                packet.listener = name
                if spec.transport != "http":
                    packet.path = spec.path
                    packet.client_port = request.client_port or 30000
                    packet.server_port = request.server_port or spec.port
                    if spec.transport != "udp":
                        packet.connection_id = (
                            request.connection_id or "test-connection"
                        )
                break
        handler = handler_type(packet)
        handler.handle_in_session(db)
        return handler.response.result

    return run
