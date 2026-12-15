"""Session-bound GameSpy web operations used by the managed SDK."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import xmltodict
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    AtlasConnection,
    AtlasSession,
    SakeStorage,
    get_engine,
)
from backends.protocols.gamespy.web_services.atlas_scoring import save_report
from backends.protocols.gamespy.web_services.data import (
    allow_owner_update,
    profile_for,
    token_digest,
)
from backends.protocols.gamespy.web_services.requests import WebRequestBase
from core.contracts.web_services.altas.report import report_model

__all__ = ["submit"]


def adapter(db, params, game, profile, digest):
    def reply(code, values=None):
        result = {"ExecuteAdapterResult": code}
        if values:
            columns = [
                {"Name": name, "Value": str(value)} for name, value in values.items()
            ]
            result["Records"] = {"Record": {"Columns": {"anyType": columns}}}
        return result

    if not allow_owner_update(db, game, params["configid"]):
        return reply("NoPermission")
    fields = params["parameters"]["FieldValue"]
    if isinstance(fields, dict):
        fields = [fields]
    values = {f["Name"]: f["Value"]["#text"] for f in fields}
    rows = (
        db.query(SakeStorage)
        .filter_by(table_id=params["configid"], game_id=game, owner_id=profile)
        .with_for_update()
    )
    now = datetime.now(UTC)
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


def atlas(db, command, params, game, profile):
    if command == "CreateSession":
        sid, cid = uuid4(), uuid4()
        db.add(AtlasSession(id=sid, game_id=game, host_id=profile, host_connection=cid))
        db.flush()
        return {"result": 0, "csid": str(sid), "ccid": str(cid)}
    sid = UUID(params["csid"])
    match = db.scalar(
        select(AtlasSession)
        .where(
            AtlasSession.id == sid,
            AtlasSession.game_id == game,
            AtlasSession.created_at > func.now() - timedelta(days=1),
        )
        .with_for_update()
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
    digest = params["snapshotDigest"]
    if (
        not isinstance(digest, str)
        or len(digest) != 64
        or len(bytes.fromhex(digest)) != 32
    ):
        raise ValueError("Invalid digest")
    report = report_model.validate_python(params["report"])
    declared = params.get("authoritative")
    if declared is not None and str(declared).lower() not in (
        "1",
        "0",
        "false",
        "true",
    ):
        raise ValueError("Invalid authority flag")
    authoritative = None if declared is None else str(declared).lower() in ("true", "1")
    save_report(db, match, cid, profile, report, digest, authoritative)
    return {"result": 0}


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
        if not 0 <= game <= 2147483647:
            raise ValueError("Invalid game")
        token = {k.lower(): v for k, v in (req.raw_request.headers or {}).items()}.get(
            "sessiontoken"
        )
        if not isinstance(token, str) or not token:
            raise ValueError("Missing session token")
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
