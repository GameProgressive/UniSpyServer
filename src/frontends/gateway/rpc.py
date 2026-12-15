"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from uuid import UUID

from core.configs import CONFIG
from core.contracts.gateway import MAX_BYTES, Request, Response
from core.contracts.listeners import ENDPOINTS, rpc_token
from core.contracts.routes import route_for
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend
from frontends.library.network.envelope import bind_sender

from . import web
from .commands import SERVICES, dispatch


def _send(path: str, envelope: dict) -> dict:
    with backend.post(
        f"{CONFIG.backend.http_url}{path}",
        json=envelope,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + rpc_token(),
        },
        timeout=(2, 30),
    ) as reply:
        if reply.status_code != 200 or len(reply.content) > 2 * MAX_BYTES:
            raise ValueError("Failed RPC")
        return reply.json()["result"]


def adapted(name: str, request: Request, send) -> Response:
    from core.contracts.sce.dnas import Result

    from . import dnas, nwmaster, tonyhawk

    if len(request.body) > ENDPOINTS[name].limit:
        return Response(status=413)

    def call(packet, data):
        envelope = packet.model_dump(mode="json")
        envelope.update(listener=name, data=data.model_dump(mode="json"))
        model = Result if name == "DNAS" else Response
        return model.model_validate(send(route_for(name, packet), envelope))

    if name in {"SVO", "SVOExtra"}:
        from . import svo

        return svo.exchange(request, call)
    if name == "Arcade":
        from . import arcade

        return arcade.exchange(request, call)
    if name in web.SERVICES:
        return web.exchange(name, request, call)
    if name in EA_PACKETS:
        from . import ea_packets

        return ea_packets.exchange(name, request, call)
    if name == "TonyHawk":
        return tonyhawk.exchange(request, call)
    if name == "DNAS":
        return dnas.exchange(request, call)
    return nwmaster.exchange(request, call)


EA_PACKETS = {"CNCLadder", "CNCOnline", "CNCMangler", "BlazeRedirector"}
ADAPTERS = {"Arcade"} | (
    web.SERVICES | EA_PACKETS | {"SVO", "SVOExtra", "NWMaster", "DNAS", "TonyHawk"}
)


def exchange(name: str, request: Request, server_id: UUID) -> Response:
    try:
        if ENDPOINTS[name].module in SERVICES:
            return dispatch(
                name,
                request,
                bind_sender(_send, server_id, request.client_ip, request.client_port),
            )
        if name in ADAPTERS:
            return adapted(name, request, _send)
        path = route_for(name, request)
        envelope = request.model_dump(mode="json")
        envelope["listener"] = name
        return Response.model_validate(_send(path, envelope))
    except (UniSpyException, ValueError, KeyError, TypeError, AttributeError):
        return Response(status=502, close=True)
