"""Binary transport for the SAKE frontend."""

from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from backends.protocols.gamespy.web_services.handlers import TransferHandler
from backends.protocols.gamespy.web_services.requests import TransferRequest
from core.contracts.web_services.sake_files import (
    FILE_PATH,
    MAX_UPLOAD_BYTES,
    METADATA,
    FileRequest,
    FileResponse,
    FileResult,
)

router = APIRouter(tags=["SAKE files"])


def _response(result: FileResponse, body: bytes = b"") -> Response:
    return Response(
        body,
        media_type="application/octet-stream",
        headers={METADATA: result.model_dump_json()},
    )


def _transfer(metadata: FileRequest, payload: bytes) -> Response:
    handler = TransferHandler(TransferRequest(metadata=metadata, payload=payload))
    handler.handle()
    result = handler.response.result
    return _response(result.metadata, result.payload)


@router.post(FILE_PATH)
async def sake_file(request: Request) -> Response:
    try:
        metadata = FileRequest.model_validate_json(request.headers[METADATA])
    except (ValueError, KeyError):
        return _response(FileResponse(result=FileResult.MISSING_PARAMETER))
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_UPLOAD_BYTES:
            return _response(FileResponse(result=FileResult.FILE_TOO_LARGE))
        body.extend(chunk)
    return await run_in_threadpool(_transfer, metadata, bytes(body))
