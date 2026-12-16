"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from uuid import UUID

from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import route_for
from core.exceptions.general import UniSpyException
from frontends.library.network.envelope import bind_sender
from frontends.library.transport.rest import send as _send

from . import web
from .commands import SERVICES, dispatch


def adapted(name: str, request: Request, send) -> Response:
    from core.contracts.listeners import GROUPS
    from core.contracts.sce.dnas import Result

    from . import dnas
    from .registry import service_type

    if len(request.body) > ENDPOINTS[name].limit:
        return Response(status=413)

    if ENDPOINTS[name].family in GROUPS["publishers"]:
        return service_type(name).protocol_client.exchange(name, request, send)

    def call(packet, data):
        envelope = packet.model_dump(mode="json")
        envelope.update(listener=name, data=data.model_dump(mode="json"))
        model = Result if name == "DNAS" else Response
        return model.model_validate(send(route_for(name, packet), envelope))

    if name in {"SVO", "SVOExtra"}:
        from . import svo

        return svo.exchange(request, call)
    if name in web.SERVICES:
        return web.exchange(name, request, call)
    if name in EA_PACKETS:
        from . import ea_packets

        return ea_packets.exchange(name, request, call)
    if name == "DNAS":
        return dnas.exchange(request, call)
    raise ValueError("Unsupported listener")


EA_PACKETS = {"CNCLadder", "CNCOnline", "CNCMangler", "BlazeRedirector"}
ADAPTERS = {"Arcade", "Team17"} | (
    web.SERVICES | EA_PACKETS | {"SVO", "SVOExtra", "NWMaster", "DNAS", "TonyHawk"}
)


def exchange(name: str, request: Request, server_id: UUID) -> Response:
    try:
        send = bind_sender(_send, server_id, request.client_ip, request.client_port)
        if ENDPOINTS[name].module in SERVICES:
            return dispatch(name, request, send)
        if name in ADAPTERS:
            return adapted(name, request, send)
        path = route_for(name, request)
        envelope = request.model_dump(mode="json")
        envelope["listener"] = name
        return Response.model_validate(send(path, envelope))
    except (UniSpyException, ValueError, KeyError, TypeError, AttributeError):
        return Response(status=502, close=True)
