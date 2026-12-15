"""Binary transport for the SAKE frontend."""

from fastapi import APIRouter, Response

from backends.library.abstractions.bounded import bounded_route
from backends.protocols.gamespy.web_services.handlers import TransferHandler
from backends.protocols.gamespy.web_services.requests import TransferRequest
from core.contracts.web_services.sake_files import (
    FILE_PATH,
    MAX_UPLOAD_BYTES,
    METADATA,
    FileResponse,
)

router = APIRouter(
    route_class=bounded_route(4 * ((MAX_UPLOAD_BYTES + 2) // 3) + 65536),
    tags=["SAKE files"],
)


def _response(result: FileResponse, body: bytes = b"") -> Response:
    return Response(
        body,
        media_type="application/octet-stream",
        headers={METADATA: result.model_dump_json()},
    )


@router.post(FILE_PATH)
def sake_file(request: TransferRequest) -> Response:
    handler = TransferHandler(request)
    handler.handle()
    result = handler.response.result
    return _response(result.metadata, result.payload)
