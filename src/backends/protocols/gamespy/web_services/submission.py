"""Session-bound GameSpy web operations used by the managed SDK."""

import hashlib
import struct
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import xmltodict
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    AtlasSession,
    AtlasConnection,
    SakeStorage,
    get_engine,
)
from backends.protocols.gamespy.web_services.data import profile_for, token_digest
from backends.protocols.gamespy.web_services.requests import WebRequestBase


def adapter(db, params, game, profile, digest):
    def reply(code, values=None):
        result = {"ExecuteAdapterResult": code}
        if values:
            columns = [
                {"Name": name, "Value": str(value)} for name, value in values.items()
            ]
            result["Records"] = {"Record": {"Columns": {"anyType": columns}}}
        return result

    fields = params["parameters"]["FieldValue"]
    if isinstance(fields, dict):
        fields = [fields]
    values = {f["Name"]: f["Value"]["#text"] for f in fields}
    rows = (
        db.query(SakeStorage)
        .filter_by(table_id=params["configid"], game_id=game, owner_id=profile)
        .with_for_update()
    )
    now = datetime.now(timezone.utc)
    if params["adapterName"] == "ReadAndLock":
        if int(values["OwnerID"]) != profile:
            return reply("NoPermission")
        row = rows.order_by(SakeStorage.id).first()
        if not row:
            return reply("RecordNotFound")
        if row.lock_until and row.lock_until > now:
            return reply("RecordLocked")
        row.lock_digest = digest
        row.lock_until = now + timedelta(seconds=60)
        result = {key: field["value"] for key, field in row.record.items()}
        result["recordid"] = row.id
        return reply("Success", result)
    if params["adapterName"] != "UpdateAndUnlock":
        return reply("NoPermission")
    row = rows.filter_by(id=int(values.pop("recordid"))).first()
    if (
        not row
        or row.lock_digest != digest
        or not row.lock_until
        or row.lock_until <= now
    ):
        return reply("NoPermission")
    record = dict(row.record)
    for name, value in values.items():
        if name not in record:
            return reply("FieldNotFound")
        entry = record[name]
        if entry["type"] in ("intValue", "int64Value", "shortValue", "byteValue"):
            value = int(value)
        elif entry["type"] == "floatValue":
            value = float(value)
        record[name] = {**entry, "value": value}
    row.record = record
    row.lock_digest = row.lock_until = None
    return reply("Success")


def validate_snapshot(payload: bytes, connection: UUID):
    # SDK v2 uses a big-endian header and MD5 with the digest bytes zeroed.
    if not 68 <= len(payload) <= 1048576 or payload[:4] != b"\0\0\0\2":
        raise ValueError("Invalid snapshot")
    if hashlib.md5(payload[:8] + bytes(16) + payload[24:]).digest() != payload[8:24]:
        raise ValueError("Invalid checksum")
    players = int.from_bytes(payload[32:34], "big")
    sections = struct.unpack_from(">6I", payload, 44)
    if sections[0] != players * 20 or 68 + sum(sections) != len(payload):
        raise ValueError("Invalid section lengths")
    if not any(
        payload[i : i + 16] == connection.bytes for i in range(68, 68 + sections[0], 20)
    ):
        raise ValueError("Missing player")


def atlas(db, command, params, game, profile):
    if command == "CreateSession":
        sid, cid = uuid4(), uuid4()
        db.add(AtlasSession(id=sid, game_id=game, host_id=profile, host_connection=cid))
        db.flush()
        return {"result": 0, "csid": str(sid), "ccid": str(cid)}
    sid = UUID(params["csid"])
    match = db.scalar(
        select(AtlasSession).where(
            AtlasSession.id == sid,
            AtlasSession.game_id == game,
            AtlasSession.created_at > func.now() - timedelta(days=1),
        )
    )
    if not match:
        return {"result": 1, "message": "Unknown session"}
    if command == "SetReportIntention":
        cid = match.host_connection if profile == match.host_id else uuid4()
        stmt = insert(AtlasConnection).values(
            id=cid, session_id=sid, profile_id=profile
        )
        cid = db.scalar(
            stmt.on_conflict_do_update(
                index_elements=[AtlasConnection.session_id, AtlasConnection.profile_id],
                set_={"profile_id": stmt.excluded.profile_id},
            ).returning(AtlasConnection.id)
        )
        return {"result": 0, "ccid": str(cid)}
    if command != "SubmitReportData":
        raise ValueError("Invalid action")
    cid = UUID(params["ccid"])
    payload = bytes.fromhex(params["snapshotData"])
    validate_snapshot(payload, cid)
    saved = db.scalar(
        update(AtlasConnection)
        .where(
            AtlasConnection.id == cid,
            AtlasConnection.session_id == sid,
            AtlasConnection.profile_id == profile,
            AtlasConnection.snapshot.is_(None),
        )
        .values(snapshot=payload, submitted_at=func.now())
        .returning(AtlasConnection.id)
    )
    return {"result": 0 if saved else 1}


def submit(request: WebRequestBase):
    req = request.data
    cmd = req.command_name
    if cmd not in (
        "ExecuteAdapter",
        "CreateSession",
        "SetReportIntention",
        "SubmitReportData",
    ):
        raise ValueError("Unsupported action")
    try:
        game = int(req.str_mapping["gameid"])
        token = str((req.raw_request.headers or {})["SessionToken"])
        with Session(get_engine()) as db, db.begin():
            profile = profile_for(db, game, token)
            if not profile:
                raise ValueError("Invalid session")
            if cmd == "ExecuteAdapter":
                result = adapter(
                    db, req.request_dict, game, profile, token_digest(token)
                )
            else:
                result = atlas(db, cmd, req.request_dict, game, profile)
    except (ValueError, TypeError, KeyError, AttributeError):
        result = (
            {"ExecuteAdapterResult": "NoPermission"}
            if cmd == "ExecuteAdapter"
            else {"result": 1, "message": "Invalid request or session"}
        )
    return {"result": {"body": xmltodict.unparse({cmd + "Response": result})}}
