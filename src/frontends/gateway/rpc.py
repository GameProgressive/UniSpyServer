"""One authenticated backend exchange per parsed packet. Never retry mutations."""

from pydantic import ValidationError

from core.configs import CONFIG
from core.contracts.gateway import MAX_BYTES, Request, Response
from core.contracts.listeners import rpc_token
from core.exceptions.general import UniSpyException
from frontends.library.network.backend_client import backend


def exchange(name: str, request: Request) -> Response:
    try:
        with backend.post(
            f"{CONFIG.backend.http_url}/internal/protocols/{name}",
            data=request.model_dump_json().encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + rpc_token(),
            },
            timeout=(2, 30),
        ) as reply:
            if reply.status_code != 200 or len(reply.content) > 2 * MAX_BYTES:
                return Response(status=502, close=True)
            return Response.model_validate_json(reply.content)
    except (UniSpyException, ValidationError):
        return Response(status=502, close=True)
