"""Bind a successful game login to authenticated listeners and connections."""

import secrets
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session
from backends.library.database.common import FrontendInfo
from .register import _online
from backends.library.database.identity import ClientSession, ClientConnection
from backends.library.database.engine import get_engine
from core.configs import CONFIG
from . import deployment
from .local_identity import digest

current: ContextVar[dict | None] = ContextVar("game_session", default=None)


def _expiry(now):
    return now + timedelta(seconds=CONFIG.backend.authentication.session_timeout)


def _bind(db, row, state):
    info = state["info"]
    key = UUID(info["connection_id"])
    listener = UUID(info["server_id"])
    existing = db.get(ClientConnection, key)
    if existing:
        if existing.session_id != row.id or existing.server_id != listener:
            raise HTTPException(403, "Connection already bound")
    else:
        db.add(ClientConnection(id=key, session_id=row.id, server_id=listener))


def validate(state):
    info = state["info"]
    key = info.get("client_session_id")
    token = info.get("client_session_token")
    if not key and not token:
        return
    now = datetime.now(UTC)
    with Session(get_engine()) as db, db.begin():
        row = db.get(ClientSession, UUID(key), with_for_update=True)
        conn = db.get(ClientConnection, UUID(info["connection_id"]))
        if (
            not row
            or row.owner_id != state["owner"]
            or row.backend_id != deployment.provider.id
            or row.revoked_at
            or row.expires_at <= now
            or not token
            or not conn
            or not secrets.compare_digest(
                conn.access_digest or row.token_digest, digest(token)
            )
            or conn.session_id != row.id
            or str(conn.server_id) != info["server_id"]
        ):
            raise ValueError("Invalid client session")
        row.last_seen = now
        row.expires_at = _expiry(now)
        state["profile"] = row.profile_id


def opened(db, profile, ticket):
    state = current.get()
    if not state:
        return
    info = state["info"]
    remote = state.get("remote")
    if (
        isinstance(deployment.provider, deployment.UniSpyNetAuthentication)
        and not remote
    ):
        raise HTTPException(403, "Platform session required")
    key = UUID(remote["client_session_id"]) if remote else uuid4()
    token = remote["client_session_token"] if remote else secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    if not CONFIG.backend.authentication.allow_concurrent and profile is not None:
        db.query(ClientSession).where(
            ClientSession.backend_id == deployment.provider.id,
            ClientSession.profile_id == profile,
            ClientSession.service == state["service"],
            ClientSession.revoked_at.is_(None),
            ClientSession.id != key,
        ).update({"revoked_at": now})
    if not remote:
        existing = db.get(ClientConnection, UUID(info["connection_id"]))
        if existing:
            previous = db.get(ClientSession, existing.session_id, with_for_update=True)
            if previous.owner_id != state["owner"] or previous.profile_id != profile:
                raise HTTPException(403, "Connection mismatch")
            if previous.revoked_at or previous.expires_at <= now:
                db.delete(existing)
                db.flush()
            else:
                key = previous.id
                previous.token_digest = digest(token)
    row = db.get(ClientSession, key)
    if not row:
        row = ClientSession(
            id=key,
            backend_id=deployment.provider.id,
            owner_id=state["owner"],
            frontend_id=UUID(info["frontend_id"]),
            instance_id=UUID(info["instance_id"]),
            profile_id=profile,
            account_id=UUID(remote["account_id"]) if remote else None,
            platform_session_id=key if remote else None,
            game=state["game"],
            service=state["service"],
            token_digest=digest(token),
            created_at=now,
            last_seen=now,
            expires_at=_expiry(now),
        )
        db.add(row)
    elif (
        row.owner_id != state["owner"]
        or row.revoked_at
        or row.expires_at <= now
        or row.profile_id != profile
    ):
        raise HTTPException(403, "Session mismatch")
    row.ticket_digest = digest(ticket) if ticket else None
    db.flush()
    _bind(db, row, state)
    state["response"] = dict(client_session_id=str(key), client_session_token=token)


def attach(db, profile, ticket=None):
    state = current.get()
    if not state:
        return
    query = db.query(ClientSession).where(
        ClientSession.owner_id == state["owner"],
        ClientSession.profile_id == profile,
        ClientSession.revoked_at.is_(None),
        ClientSession.expires_at > datetime.now(UTC),
    )
    query = query.where(ClientSession.ticket_digest.is_not(None))
    if ticket:
        query = query.where(ClientSession.ticket_digest == digest(ticket))
    rows = query.limit(2).all()
    if len(rows) == 1:
        _bind(db, rows[0], state)
        connection = db.get(ClientConnection, UUID(state["info"]["connection_id"]))
        token = secrets.token_urlsafe(32)
        connection.access_digest = digest(token)
        state["response"] = dict(
            client_session_id=str(rows[0].id), client_session_token=token
        )
    elif ticket:
        raise HTTPException(403, "Session unavailable")


def require_profile(profile):
    state = current.get()
    if state and (profile is None or state.get("profile") != profile):
        raise HTTPException(403, "Session does not own profile")


def logout(db):
    state = current.get()
    if state and state["info"].get("client_session_id"):
        row = db.get(ClientSession, UUID(state["info"]["client_session_id"]))
        row.revoked_at = datetime.now(UTC)
        state["response"] = {"closed": True}
        state["close"] = row.platform_session_id


def maintenance():
    provider = deployment.provider
    online = isinstance(provider, deployment.UniSpyNetAuthentication)
    if online:
        provider.refresh()
    now = datetime.now(UTC)
    with Session(get_engine()) as db, db.begin():
        live = db.query(ClientSession).where(
            ClientSession.backend_id == provider.id, ClientSession.revoked_at.is_(None)
        )
        leases = (
            db.query(ClientConnection.id)
            .join(FrontendInfo, FrontendInfo.server_id == ClientConnection.server_id)
            .where(
                ClientConnection.session_id == ClientSession.id,
                FrontendInfo.instance_id == ClientSession.owner_id,
                _online(),
            )
            .exists()
        )
        live.where((ClientSession.expires_at <= now) | ~leases).update(
            {"revoked_at": now}, synchronize_session=False
        )
        if online:
            ids = [row.id for row in live.with_entities(ClientSession.id)]
            for offset in range(0, len(ids), 500):
                batch = ids[offset : offset + 500]
                accepted = set(provider.sessions(batch))
                invalid = [i for i in batch if str(i) not in accepted]
                if invalid:
                    live.where(ClientSession.id.in_(invalid)).update(
                        {"revoked_at": now}
                    )
