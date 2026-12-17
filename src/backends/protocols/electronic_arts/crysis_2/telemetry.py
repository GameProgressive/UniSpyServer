"""Crysis 2 telemetry uploads, retaining both the logical file and individual writes."""

import hashlib
import json
import time
import unicodedata
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

import core.contracts.electronic_arts.crysis_2_requests as fnt
from backends.library.database.protocols.electronic_arts import (
    EaCrysis2TelemetryFiles,
    EaCrysis2TelemetryUploads,
)
from core.contracts.electronic_arts.crysis_2_results import Crysis2Result
from core.settings import runtime_options

from . import data as storage

UPLOAD_PATHS = {
    "/mycrysislite_dev/telemetry/filestore.php",
    "/~cryuser/telemetry/filestore.php",
    "/~steven/telemetry/filestore.php",
}
_MAX_BYTES = 64 * 1024**2

# PostgreSQL locks the competing version of the row even on a concurrent first
# append. A rejected write must not leave a corresponding history entry.
incoming_cte = sa.select(
    sa.cast(sa.bindparam("payload"), sa.LargeBinary).label("data")
).cte("incoming")
incoming = pg.insert(EaCrysis2TelemetryFiles).from_select(
    ["file_id", "payload"],
    sa.select(sa.bindparam("identity"), incoming_cte.c.data).select_from(incoming_cte),
    include_defaults=False,
)
changed_cte = (
    incoming.on_conflict_do_update(
        index_elements=["file_id"],
        set_={
            "payload": sa.case(
                (
                    sa.bindparam("append"),
                    EaCrysis2TelemetryFiles.payload.op("||")(incoming.excluded.payload),
                ),
                else_=incoming.excluded.payload,
            ),
            "updated_at": sa.func.clock_timestamp(),
        },
        where=sa.or_(
            sa.not_(sa.bindparam("append")),
            (
                (
                    sa.func.octet_length(EaCrysis2TelemetryFiles.payload)
                    + sa.func.octet_length(incoming.excluded.payload)
                )
                <= sa.bindparam("max_bytes")
            ),
        ),
    )
    .returning(EaCrysis2TelemetryFiles.file_id)
    .execution_options(dml_strategy="orm")
    .cte("changed")
)
_COMMIT = (
    pg.insert(EaCrysis2TelemetryUploads)
    .from_select(
        ["upload_id", "file_id", "metadata", "payload"],
        sa.select(
            sa.bindparam("upload_id"),
            changed_cte.c.file_id,
            sa.cast(sa.type_coerce(sa.bindparam("metadata"), sa.Text), pg.JSONB),
            incoming_cte.c.data,
        ).select_from(sa.join(changed_cte, incoming_cte, sa.true())),
        include_defaults=False,
    )
    .returning(EaCrysis2TelemetryUploads.upload_id)
    .execution_options(dml_strategy="orm")
)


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


def store(db: Session, request: fnt.Crysis2Request) -> Crysis2Result:
    try:
        limit = int(
            runtime_options.get("UNISPY_CRYSIS2_MAX_UPLOAD_BYTES", str(_MAX_BYTES))
        )
        if not 0 < limit <= _MAX_BYTES:
            raise ValueError("Invalid telemetry limit")
    except ValueError:
        return Crysis2Result(status=503)
    if len(request.body) > limit:
        return Crysis2Result(status=413)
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
        return Crysis2Result(status=400)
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
    return Crysis2Result(status=200 if changed else 413)
