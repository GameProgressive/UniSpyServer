"""Session-bound GameSpy web operations used by the managed SDK."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    AtlasConnection,
    AtlasSession,
    SakeStorage,
)
from backends.protocols.gamespy.certificate import verify

from .atlas_scoring import save_report
from .data import (
    allow_owner_update,
    profile_for,
    token_digest,
)
from .requests import SubmissionRequest

__all__ = ["submit"]


def adapter(db, req, game, profile, digest):
    fields = req.adapter_fields

    def reply(code, values=None):
        return {"outcome": code, "values": values}

    if fields is None:
        return reply("denied")
    if not allow_owner_update(db, game, req.adapter_table):
        return reply("denied")
    values = dict(fields)
    rows = (
        db.query(SakeStorage)
        .filter_by(table_id=req.adapter_table, game_id=game, owner_id=profile)
        .with_for_update()
    )
    now = datetime.now(UTC)
    if req.adapter_action == "lock":
        if req.adapter_owner_id != profile:
            return reply("denied")
        row = rows.order_by(SakeStorage.id).first()
        if not row:
            return reply("missing")
        if row.lock_until and row.lock_until > now:
            return reply("locked")
        row.lock_digest = digest
        row.lock_until = now + timedelta(seconds=60)
        result = {key: field["value"] for key, field in row.record.items()}
        return {**reply("ok", result), "record_id": row.id}
    if req.adapter_action not in ("describe", "update"):
        return reply("denied")
    row = rows.filter_by(id=req.adapter_record_id).first()
    if (
        not row
        or row.lock_digest != digest
        or not row.lock_until
        or row.lock_until <= now
    ):
        return reply("denied")
    if req.adapter_action == "describe":
        return reply("ok", {key: field["type"] for key, field in row.record.items()})
    record = dict(row.record)
    for name, value in values.items():
        if name not in record:
            return reply("unknown_field")
        if value["type"] != record[name]["type"]:
            return reply("denied")
        record[name] = value
    row.record = record
    row.lock_digest = row.lock_until = None
    return reply("ok")


def atlas(db, command, game, profile, request):
    sid, cid = request.session_id, request.connection_id
    if sid is None or cid is None:
        raise ValueError("Missing session or connection")
    if command == "CreateSession":
        db.add(AtlasSession(id=sid, game_id=game, host_id=profile, host_connection=cid))
        db.flush()
        return {"outcome": "ok", "session_id": str(sid), "connection_id": str(cid)}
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
        return {"outcome": "unknown_session"}
    if command == "SetReportIntention":
        cid = match.host_connection if profile == match.host_id else cid
        stmt = insert(AtlasConnection).values(
            id=cid, session_id=sid, profile_id=profile
        )
        cid = db.scalar(
            stmt.on_conflict_do_update(
                index_elements=[AtlasConnection.session_id, AtlasConnection.profile_id],
                set_={"profile_id": stmt.excluded.profile_id},
            ).returning(AtlasConnection.id)
        )
        return {"outcome": "ok", "connection_id": str(cid)}
    if command not in ("SubmitReportData", "SubmitReport"):
        raise ValueError("Invalid action")
    report, digest = request.report, request.snapshot_digest
    if report is None or digest is None:
        raise ValueError("Missing snapshot")
    authoritative = request.authoritative
    save_report(db, match, cid, profile, report, digest, authoritative)
    return {"outcome": "ok"}


def certificate_profile(
    db: Session, identity: tuple[int, int] | None, game: int
) -> int | None:
    if (
        not isinstance(identity, (list, tuple))
        or len(identity) != 2
        or not all(type(x) is int and x > 0 for x in identity)
    ):
        return None
    return verify(db, (identity[0], identity[1]), game)


def submit(request: SubmissionRequest, db: Session) -> dict:
    req = request.data
    cmd = req.command_name
    if cmd not in (
        "ExecuteAdapter",
        "CreateSession",
        "SetReportIntention",
        "SubmitReportData",
        "SubmitReport",
    ):
        raise ValueError("Unsupported action")
    try:
        game = req.game_id
        if game is None or not 0 <= game <= 2147483647:
            raise ValueError("Invalid game")
        token = req.session_token
        with db.begin_nested():
            if cmd != "ExecuteAdapter" and (
                req.certificate_present or cmd == "SubmitReport" or req.competition
            ):
                profile = certificate_profile(db, req.identity, game)
            elif isinstance(token, str) and token:
                profile = profile_for(db, game, token)
            else:
                raise ValueError("Missing session token")
            if not profile:
                raise ValueError("Invalid session")
            if cmd == "ExecuteAdapter":
                result = adapter(
                    db,
                    req,
                    game,
                    profile,
                    token_digest(token),
                )
            else:
                result = atlas(db, cmd, game, profile, req)
    except (ValueError, TypeError, KeyError, AttributeError):
        result = (
            {"outcome": "denied"} if cmd == "ExecuteAdapter" else {"outcome": "invalid"}
        )
    return result
