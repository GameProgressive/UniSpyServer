"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from uuid import UUID

from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS
from core.exceptions.general import UniSpyException
from frontends.library.network.envelope import bind_sender
from frontends.library.transport.rest import send as _send

from .commands import SERVICES, dispatch
from .registry import service_type

ADAPTERS = {k for k, v in ENDPOINTS.items() if v.module not in SERVICES}


def adapted(name: str, request: Request, send) -> Response:
    if len(request.body) > ENDPOINTS[name].limit:
        return Response(status=413)
    return service_type(name).protocol_client.exchange(name, request, send)


def exchange(name: str, request: Request, server_id: UUID) -> Response:
    try:
        send = bind_sender(_send, server_id, request.client_ip, request.client_port)
        if ENDPOINTS[name].module in SERVICES:
            return dispatch(name, request, send)
        return adapted(name, request, send)
    except (UniSpyException, ValueError, KeyError, TypeError, AttributeError):
        return Response(status=502, close=True)
