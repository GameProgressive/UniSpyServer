"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from core.configs import CONFIG
from core.contracts.gateway import MAX_BYTES, Request, Response
from core.contracts.listeners import ENDPOINTS, rpc_token
from core.contracts.routes import route_for
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend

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

    def call(packet, data):
        envelope = packet.model_dump(mode="json")
        envelope.update(listener=name, data=data.model_dump(mode="json"))
        model = Result if name == "DNAS" else Response
        return model.model_validate(send(route_for(name, packet), envelope))

    if name == "TonyHawk":
        return tonyhawk.exchange(request, call)
    if name == "DNAS":
        return dnas.exchange(request, call)
    return nwmaster.exchange(request, call)


ADAPTERS = {"NWMaster", "DNAS", "TonyHawk"}


def exchange(name: str, request: Request) -> Response:
    try:
        if ENDPOINTS[name].module in SERVICES:
            return dispatch(name, request, _send)
        if name in ADAPTERS:
            return adapted(name, request, _send)
        path = route_for(name, request)
        envelope = request.model_dump(mode="json")
        envelope["listener"] = name
        return Response.model_validate(_send(path, envelope))
    except (UniSpyException, ValueError, KeyError, TypeError, AttributeError):
        return Response(status=502, close=True)
