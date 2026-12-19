"""GameSpy ghttp SAKE file protocol, separate from the SOAP storage protocol."""

import re
from email.parser import BytesHeaderParser
from threading import BoundedSemaphore
from urllib.parse import parse_qs

import core.contracts.web_services.sake_files as files
from core.contracts.web_services.sake_files import (
    FILE_PATH,
    MAX_UPLOAD_BYTES,
    METADATA,
    FileRequest,
    FileResponse,
    FileResult,
)
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_handler import HttpHandler
from frontends.library.network.envelope import client_body

_UPLOAD = "/sakefileserver/upload.aspx"
_STREAM = "/sakefileserver/uploadstream.aspx"
_DOWNLOAD = "/sakefileserver/download.aspx"
# Large binary bodies share the SOAP listener. Limit concurrent buffers without
# occupying all its workers when the storage service is busy.
_TRANSFERS = BoundedSemaphore(8)
_STATUS = {
    FileResult.SUCCESS: 200,
    FileResult.BAD_METHOD: 405,
    FileResult.BAD_FILE_COUNT: 400,
    FileResult.MISSING_PARAMETER: 400,
    FileResult.FILE_NOT_FOUND: 200,
    FileResult.FILE_TOO_LARGE: 413,
    FileResult.SERVER_ERROR: 500,
}


def _send(handler: HttpHandler, response: FileResponse, body: bytes = b"") -> None:
    # The SDK searches for these header names using case-sensitive strstr.
    handler.send_response(_STATUS[response.result])
    handler.send_header("Sake-File-Result", str(response.result.value))
    handler.send_header("Content-Length", str(len(body)))
    if response.file_id is not None:
        handler.send_header("Sake-File-Id", str(response.file_id))
    elif response.result == FileResult.SUCCESS:
        handler.send_header("Content-Type", response.media_type)
        handler.send_header("Sake-File-Type", response.media_type)
        handler.send_header("X-Content-Type-Options", "nosniff")
        disposition = "attachment"
        if response.file_name:
            name = response.file_name.replace("\\", "\\\\").replace('"', '\\"')
            disposition += f'; filename="{name}"'
        handler.send_header("Content-Disposition", disposition)
    handler.end_headers()
    handler.conn._client.log_network_sending(body)
    if body:
        handler.wfile.write(body)
    handler.close_connection = True


def _upload(handler: HttpHandler, stream: bool) -> tuple[str | None, str, bytes]:
    raw = handler.read_body(MAX_UPLOAD_BYTES + 64 * 1024)
    handler.conn._client.log_network_receving(raw)
    if handler.headers.get_content_type() != "multipart/form-data":
        if stream:
            return None, "application/octet-stream", raw
        raise ValueError("Expected multipart upload")
    # ghttp's unquoted boundary contains '<' and '>'. The stdlib compat32
    # parser accepts it. Parse only the MIME headers, never decode file bytes.
    boundary = handler.headers.get_boundary()
    if not boundary or not re.fullmatch(r"[!-~]{1,70}", boundary):
        raise ValueError("Invalid boundary")
    marker = b"--" + boundary.encode("ascii")
    split = raw.find(b"\r\n\r\n", 0, 64 * 1024)
    if not raw.startswith(marker + b"\r\n") or split < len(marker) + 2:
        raise ValueError("Missing multipart header")
    part = BytesHeaderParser().parsebytes(raw[len(marker) + 2 : split + 4])
    if part.defects or part.get_content_disposition() != "form-data":
        raise ValueError("Expected form-data")
    # Only a full delimiter line ends a part. A binary payload may contain
    # arbitrary prefixes of the boundary string.
    end = re.search(rb"\r\n" + re.escape(marker) + rb"(?:--)?(?:\r\n|$)", raw)
    if (
        end is None
        or end.start() < split + 4
        or raw[end.start() :]
        not in (b"\r\n" + marker + b"--", b"\r\n" + marker + b"--\r\n")
    ):
        raise ValueError("Expected one complete file")
    name = part.get_filename()
    if name:
        name = re.split(r"[/\\]", name)[-1]
        if not name.isascii() or not name.isprintable() or name in {".", ".."}:
            name = None
    media_type = (
        part.get_content_type()
        if "Content-Type" in part
        else "application/octet-stream"
    )
    return name or None, media_type, raw[split + 4 : end.start()]


def _identifier(params: dict[str, list[str]], key: str) -> int:
    values = params.get(key, [])
    if len(values) != 1 or not re.fullmatch("[0-9]{1,10}", values[0]):
        raise ValueError("Missing or invalid file parameter")
    return int(values[0])


def handle_file(handler: HttpHandler) -> bool:
    path, _, query = handler.path.partition("?")
    path = path.lower()
    # SDK builds with UNISPY_FORCE_IP omit the service path completely.
    if path == "/" and "gameid=" in query and "pid=" in query:
        path = _DOWNLOAD if "fileid=" in query else _UPLOAD
    if path not in {_UPLOAD, _STREAM, _DOWNLOAD}:
        return False
    if not _TRANSFERS.acquire(blocking=False):
        _send(handler, FileResponse(result=FileResult.SERVER_ERROR))
        return True
    try:
        return _transfer(handler, path, query)
    finally:
        _TRANSFERS.release()


def _transfer(handler: HttpHandler, path: str, query: str) -> bool:
    download = path == _DOWNLOAD

    def fail(code: FileResult) -> bool:
        _send(handler, FileResponse(result=code))
        return True

    if handler.command != ("GET" if download else "POST"):
        return fail(FileResult.BAD_METHOD)
    try:
        params = parse_qs(query, keep_blank_values=True, max_num_fields=16)
        if not download and "fileid" in params:
            raise ValueError("Cannot overwrite a file")
        if len(handler.headers.get_all("SessionToken", [])) > 1:
            raise ValueError("Conflicting session headers")
        request = FileRequest(
            game_id=_identifier(params, "gameid"),
            profile_id=_identifier(params, "pid"),
            file_id=_identifier(params, "fileid") if download else None,
            session_token=handler.headers.get("SessionToken"),
        )
    except ValueError:
        return fail(FileResult.MISSING_PARAMETER)

    payload = b""
    if not download:
        try:
            name, media_type, payload = _upload(handler, path == _STREAM)
            if len(payload) > MAX_UPLOAD_BYTES:
                return fail(FileResult.FILE_TOO_LARGE)
            request = FileRequest(
                **{**request.model_dump(), "file_name": name, "media_type": media_type}
            )
        except OverflowError:
            return fail(FileResult.FILE_TOO_LARGE)
        except ValueError:
            return fail(FileResult.BAD_FILE_COUNT)

    try:
        reply = backend.post(
            CONFIG.frontend.backend.http_url + FILE_PATH,
            json=client_body(
                handler.conn,
                files.TransferRequest(metadata=request, payload=payload).model_dump(
                    mode="json"
                ),
            ),
        )
        if reply.status_code != 200:
            return fail(FileResult.SERVER_ERROR)
        response = FileResponse.model_validate_json(reply.headers[METADATA])
    except (KeyError, ValueError, UniSpyException):
        return fail(FileResult.SERVER_ERROR)
    _send(handler, response, reply.content)
    return True
