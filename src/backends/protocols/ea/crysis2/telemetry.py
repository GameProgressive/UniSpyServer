"""Crysis 2 telemetry uploads, retaining both the logical file and individual writes."""

from core.settings import runtime_options
import hashlib
import json
import time
import unicodedata
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

import core.contracts.ea.crysis2_requests as fnt
from core.contracts.gateway import Response

from . import data as storage

UPLOAD_PATHS = {
    "/mycrysislite_dev/telemetry/filestore.php",
    "/~cryuser/telemetry/filestore.php",
    "/~steven/telemetry/filestore.php",
}
_MAX_BYTES = 64 * 1024**2

# PostgreSQL locks the competing version of the row even on a concurrent first
# append. A rejected write must not leave a corresponding history entry.
_COMMIT = text("""
    WITH incoming AS (SELECT CAST(:payload AS bytea) AS data),
    changed AS (
        INSERT INTO ea.crysis2_telemetry_files AS current_file(file_id, payload)
        SELECT :identity, data FROM incoming
        ON CONFLICT (file_id) DO UPDATE SET
            payload = CASE WHEN :append THEN current_file.payload || excluded.payload
                           ELSE excluded.payload END,
            updated_at = clock_timestamp()
        WHERE NOT :append OR octet_length(current_file.payload) +
              octet_length(excluded.payload) <= :max_bytes
        RETURNING file_id
    )
    INSERT INTO ea.crysis2_telemetry_uploads (upload_id, file_id, metadata, payload)
    SELECT :upload_id, changed.file_id, CAST(:metadata AS jsonb), incoming.data
    FROM changed CROSS JOIN incoming
    RETURNING upload_id
""")


def _flag(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized not in ("0", "1", "true", "false"):
        raise ValueError("Invalid telemetry flag")
    return normalized in ("1", "true")


def _identity(fields: dict[str, str], is_server: bool) -> str:
    digest = hashlib.sha256()
    for key in ("session2", "client", "platform", "filename"):
        value = fields[key]
        binary = value.encode()
        if not 1 <= len(binary) <= 1024 or any(
            unicodedata.category(c) == "Cc" for c in value
        ):
            raise ValueError("Invalid telemetry identity")
        digest.update(len(binary).to_bytes(8, "big"))
        digest.update(binary)
    digest.update(bytes([is_server]))
    return digest.hexdigest()


def store(db: Session, request: fnt.Crysis2Request) -> Response:
    try:
        limit = int(
            runtime_options.get("UNISPY_CRYSIS2_MAX_UPLOAD_BYTES", str(_MAX_BYTES))
        )
        if not 0 < limit <= _MAX_BYTES:
            raise ValueError("Invalid telemetry limit")
    except ValueError:
        return Response(status=503)
    if len(request.body) > limit:
        return Response(status=413)
    try:
        params = request.command.parameters()
        fields = dict(params)
        if len(fields) != len(params) or "\0" in fields.get("tags", ""):
            raise ValueError("Invalid telemetry metadata")
        is_server = _flag(fields["isserver"])
        append = _flag(fields["append"])
        stream = _flag(fields.get("isstream", "0"))
        identity = _identity(fields, is_server)
    except (ValueError, KeyError):
        return Response(status=400)
    upload_id = uuid4()
    metadata = {
        "upload_id": str(upload_id),
        "logical_file_id": identity,
        "received_at_unix_ms": time.time_ns() // 1_000_000,
        "remote_ip": request.client_ip,
        "filename": fields["filename"],
        "session": fields["session2"],
        "client": fields["client"],
        "platform": fields["platform"],
        "is_server": is_server,
        "append": append,
        "is_stream": stream,
        "tags": fields.get("tags"),
        "content_type": request.headers.get("content-type"),
        "payload_bytes": len(request.body),
    }
    changed = storage.query_store(
        db,
        _COMMIT,
        {
            "payload": request.body,
            "identity": identity,
            "append": append,
            "max_bytes": limit,
            "upload_id": upload_id,
            "metadata": json.dumps(metadata),
        },
    )
    return Response(status=200 if changed else 413)
