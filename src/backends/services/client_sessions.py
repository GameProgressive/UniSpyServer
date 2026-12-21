"""One cluster session per user, independently revocable launch credentials."""

import secrets
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from backends.library.database.identity import (
    AccountLink,
    Binding,
    ClientSession,
    ClientConnection,
    Node,
)
from backends.library.database.engine import get_engine
from core.configs import CONFIG
from . import deployment
from .local_identity import digest

current: ContextVar[dict | None] = ContextVar("game_session", default=None)


def _expiry(now):
    return now + timedelta(seconds=CONFIG.backend.authentication.session_timeout)


def _require(condition):
    if not condition:
        raise HTTPException(403, "Unauthorized user binding")


def _connection(db, state, profile=None):
    info = state["info"]
    key = UUID(info["connection_id"])
    server = UUID(info["server_id"])
    stmt = insert(ClientConnection).values(
        id=key,
        owner_id=state["owner"],
        server_id=server,
        game=state.get("game", ""),
        service=state.get("service", ""),
        profile_id=profile,
    )
    db.execute(stmt.on_conflict_do_nothing())
    conn = db.get(ClientConnection, key)
    _require(conn and conn.owner_id == state["owner"] and conn.server_id == server)
    if profile is not None:
        conn.profile_id = profile
    state["profile"] = conn.profile_id


def validate(state):
    info = state["info"]
    key, token = info.get("client_session_id"), info.get("client_session_token")
    if state.get("hosted"):
        return validate_hosted(state, key, token)
    if not key and not token:
        return
    now = datetime.now(UTC)
    with Session(get_engine()) as db, db.begin():
        row = db.get(ClientSession, UUID(key), with_for_update=True)
        binding = db.get(Binding, state["owner"], with_for_update=True)
        if (
            not row
            or row.backend_id != deployment.provider.id
            or row.revoked_at
            or row.expires_at <= now
            or not binding
            or binding.session_id != row.id
            or binding.expires_at <= now
            or (
                binding.remote_id
                and binding.verified_at + timedelta(seconds=150) <= now
            )
            or not token
            or not secrets.compare_digest(binding.token_digest, digest(token))
        ):
            raise ValueError("Invalid session")
        if state.get("subject") and str(row.user_id) != state["subject"]:
            raise ValueError("Session mismatch")
        if not state.get("control"):
            _connection(db, state)
        row.expires_at = binding.expires_at = _expiry(now)
        state.update(user=row.user_id, session=row.id)


def linked(db, domain, account):
    state = current.get()
    if not state or not state.get("user"):
        return False
    link = db.get(AccountLink, (deployment.provider.id, domain, str(account)))
    return link is not None and link.user_id == state["user"]


def opened(db, profile, *, domain="gamespy", account=None):
    state = current.get()
    if not state:
        return
    info = state["info"]
    remote = state.get("remote")
    backend = deployment.provider.id
    identity = state.get("user") or (UUID(remote["account_id"]) if remote else None)
    account_key = str(account if account is not None else profile)
    if not identity and isinstance(
        deployment.provider, deployment.UniSpyNetAuthentication
    ):
        _require(not state.get("hosted"))
        # A pre-existing explicit link and operator approval are both required.
        prior = db.get(AccountLink, (backend, domain, account_key))
        _require(prior and str(prior.user_id) == state.get("subject"))
        remote = deployment.provider.post(
            "auth/linked-session",
            dict(
                frontend_token=info["frontend_token"],
                listener_id=info["server_id"],
                connection_id=info["connection_id"],
                login_request_id=info["login_request_id"],
                game=state["game"],
                service=state["service"],
            ),
            deployment.provider.refresh(),
        )
        state["remote"] = remote
        identity = UUID(remote["account_id"])
        _require(identity == prior.user_id)
    db.execute(
        insert(AccountLink)
        .values(
            backend_id=backend,
            domain=domain,
            account_key=account_key,
            user_id=identity or uuid4(),
        )
        .on_conflict_do_nothing()
    )
    link = db.get(AccountLink, (backend, domain, account_key))
    _require(link and (not identity or link.user_id == identity))
    if state.get("session"):
        _connection(db, state, profile)
        return
    _require(remote or isinstance(deployment.provider, deployment.LocalAuthentication))
    now = datetime.now(UTC)
    user = link.user_id
    db.scalar(
        select(
            func.pg_advisory_xact_lock(
                int.from_bytes(user.bytes[:8], "big", signed=True)
            )
        )
    )
    row = (
        db.query(ClientSession)
        .where(
            ClientSession.backend_id == backend,
            ClientSession.user_id == user,
            ClientSession.revoked_at.is_(None),
        )
        .with_for_update()
        .one_or_none()
    )
    wanted = UUID(remote["client_session_id"]) if remote else None
    if row and (row.expires_at <= now or (wanted and wanted != row.id)):
        row.revoked_at = now
        db.flush()
        row = None
    if not row:
        row = ClientSession(
            id=wanted or uuid4(),
            backend_id=backend,
            user_id=user,
            created_at=now,
            expires_at=_expiry(now),
        )
        db.add(row)
        db.flush()
    if not CONFIG.backend.authentication.allow_concurrent:
        db.query(Binding).where(
            Binding.session_id == row.id, Binding.owner_id != state["owner"]
        ).delete()
    previous = db.get(Binding, state["owner"], with_for_update=True)
    if state.get("hosted") and previous and previous.expires_at > now:
        _require(
            previous.session_id == row.id
            and db.get(ClientConnection, UUID(info["connection_id"])) is None
        )
    if previous and previous.session_id != row.id:
        _require(
            previous.expires_at <= now
            or db.get(ClientSession, previous.session_id).revoked_at
        )
        db.delete(previous)
        db.flush()
    token = remote["client_session_token"] if remote else secrets.token_urlsafe(32)
    db.merge(
        Binding(
            owner_id=state["owner"],
            session_id=row.id,
            frontend_id=UUID(info["frontend_id"]),
            instance_id=UUID(info["instance_id"]),
            remote_id=UUID(remote["binding_id"]) if remote else None,
            token_digest=digest(token),
            verified_at=now,
            expires_at=_expiry(now),
        )
    )
    db.flush()
    _connection(db, state, profile)
    if state.get("hosted"):
        conn = db.get(ClientConnection, UUID(info["connection_id"]))
        _required_record(conn).token_digest = digest(token)
    state.update(
        user=user,
        session=row.id,
        response=dict(client_session_id=str(row.id), client_session_token=token),
    )


def attach(db, profile):
    state = current.get()
    if not state:
        return
    _require(state.get("user"))
    from backends.library.database.gamespy import Profiles

    record = db.get(Profiles, profile)
    _require(record and linked(db, "gamespy", record.user_id))
    _connection(db, state, profile)


def require_profile(profile):
    state = current.get()
    if state:
        _require(
            state.get("user")
            and profile is not None
            and state.get("profile") == profile
        )


def logout(db):
    state = current.get()
    if state and state.get("session"):
        if state.get("hosted"):
            state["response"] = {"detached": True}
        db.query(ClientConnection).where(
            ClientConnection.id == UUID(state["info"]["connection_id"]),
            ClientConnection.owner_id == state["owner"],
        ).delete()


def sign_out():
    state = current.get()
    if not state or not state.get("session"):
        raise HTTPException(401, "Session required")
    with Session(get_engine()) as db, db.begin():
        row = db.get(ClientSession, state["session"], with_for_update=True)
        if row is None:
            raise HTTPException(401, "Expired session")
        row.revoked_at = datetime.now(UTC)
        state["close"] = [
            b.remote_id
            for b in db.query(Binding).filter_by(session_id=row.id)
            if b.remote_id
        ]
        db.query(Binding).filter_by(session_id=row.id).delete()
    return {"info": {"closed": True}}


def maintenance():
    provider = deployment.provider
    now = datetime.now(UTC)
    with Session(get_engine()) as db, db.begin():
        db.execute(text("DELETE FROM common.player_handoffs WHERE expires_at<=now()"))
        db.merge(Node(id=provider.instance, backend_id=provider.id, last_seen=now))
        db.query(Binding).where(Binding.expires_at <= now).delete()
        db.query(ClientSession).where(
            ClientSession.revoked_at.is_(None), ClientSession.expires_at <= now
        ).update({"revoked_at": now})
        db.query(ClientSession).where(
            ClientSession.revoked_at < now - timedelta(days=7)
        ).delete()
        from backends.library.database.identity import Subscription

        db.query(Subscription).where(
            Subscription.updated_at < now - timedelta(days=1)
        ).delete()
        db.query(Node).where(Node.last_seen < now - timedelta(days=1)).delete()
    if not isinstance(provider, deployment.UniSpyNetAuthentication):
        return
    provider.refresh()
    with Session(get_engine()) as db, db.begin():
        # Claim due rows without blocking validation or another worker's batch.
        due = (
            db.query(Binding)
            .where(
                Binding.remote_id.is_not(None),
                Binding.verified_at < now - timedelta(seconds=20),
            )
            .order_by(Binding.verified_at)
            .with_for_update(skip_locked=True)
            .limit(500)
            .all()
        )
        if due:
            accepted = set(provider.sessions([b.remote_id for b in due]))
            for binding in due:
                if str(binding.remote_id) in accepted:
                    binding.verified_at = now
                else:
                    db.delete(binding)


def active():
    return bool((current.get() or {}).get("session"))


def require_user():
    if current.get() is not None:
        _require(active())


def gamespy_account(user_id):
    """Filter an ORM query by the explicit account link for this launch."""
    from sqlalchemy import String, cast

    state = current.get()
    if not state or not state.get("user"):
        raise HTTPException(401, "Login required")
    return (
        select(AccountLink.user_id)
        .where(
            AccountLink.backend_id == deployment.provider.id,
            AccountLink.domain == "gamespy",
            AccountLink.account_key == cast(user_id, String),
            AccountLink.user_id == state["user"],
        )
        .exists()
    )


def gamespy_profile(db):
    from backends.library.database.gamespy import Profiles, Users

    state = current.get()
    if not state or not state.get("user"):
        return None
    rows = (
        db.query(ClientConnection.profile_id)
        .join(Profiles, Profiles.id == ClientConnection.profile_id)
        .join(Users, Users.id == Profiles.user_id)
        .where(
            ClientConnection.owner_id == state["owner"],
            gamespy_account(Users.id),
            Users.deleted.is_(False),
            Users.banned.is_(False),
            ClientConnection.service.ilike("%gamespy%"),
        )
        .distinct()
        .limit(2)
        .all()
    )
    return rows[0][0] if len(rows) == 1 else None


def select_persona(db, issuer, partner, namespace, account, profile, nick, unique=None):
    from backends.library.database.identity import SessionPersona

    state = current.get()
    if state and state.get("session"):
        db.merge(
            SessionPersona(
                owner_id=state["owner"],
                partner_id=partner,
                namespace_id=namespace,
                issuer=issuer,
                attributes=dict(
                    partner_account_key=str(account),
                    partner_profile_key=str(profile),
                    nick=nick,
                    uniquenick=unique,
                ),
            )
        )
        db.flush()


def persona(db, partner=None, namespace=None):
    """Use a server-recorded selection, never a caller-supplied profile claim."""
    from backends.library.database.identity import SessionPersona
    from backends.services.partner_auth.service import Resolved

    state = current.get()
    if not state or not state.get("session"):
        return None
    q = db.query(SessionPersona).filter_by(owner_id=state["owner"])
    if partner is not None:
        q = q.filter_by(partner_id=partner)
    if namespace is not None:
        q = q.filter_by(namespace_id=namespace)
    rows = q.limit(2).all()
    if len(rows) != 1:
        return None
    item = rows[0]
    return Resolved.model_validate(
        dict(
            item.attributes,
            issuer=item.issuer,
            partnerid=item.partner_id,
            namespaceid=item.namespace_id,
            partner_challenge="session",
            nonce="local",
            token_hash="0" * 64,
            expires_at=int(_expiry(datetime.now(UTC)).timestamp()),
        )
    )


def offer(db, value):
    """Record only credentials issued during authenticated protocol operations."""
    state = current.get()
    if not state or not state.get("hosted") or not state.get("session"):
        return
    if not isinstance(value, str) or not 16 <= len(value) <= 512:
        return
    db.execute(
        text("""INSERT INTO common.player_handoffs(transport,verifier,owner_id,expires_at)
        VALUES(:transport,:verifier,:owner,:expires) ON CONFLICT DO NOTHING"""),
        dict(
            transport=state["transport"],
            verifier=digest(value),
            owner=state["owner"],
            expires=_expiry(datetime.now(UTC)),
        ),
    )


def _required_record(record):
    if record is None:
        raise HTTPException(403, "Unknown player binding")
    return record


def validate_hosted(state, key, token):
    """A transport lease alone cannot attach an arbitrary socket to a player."""
    info = state["info"]
    handoff = info.get("continuation")
    if not (key or token or handoff):
        return
    now = datetime.now(UTC)
    connection = UUID(info["connection_id"])
    server = UUID(info["server_id"])
    with Session(get_engine()) as db, db.begin():
        conn = db.get(ClientConnection, connection)
        if handoff:
            _require(not token and not key and not state["control"] and not conn)
            owner = db.scalar(
                text("""SELECT owner_id FROM common.player_handoffs
                WHERE transport=:transport AND verifier=:verifier AND expires_at>now()"""),
                dict(transport=state["transport"], verifier=digest(handoff)),
            )
            _require(owner)
        else:
            _require(
                conn
                and conn.server_id == server
                and conn.token_digest
                and token
                and key
                and secrets.compare_digest(conn.token_digest, digest(token))
            )
            owner = _required_record(conn).owner_id
        binding = _required_record(db.get(Binding, owner))
        _require(
            binding
            and binding.frontend_id == UUID(info["frontend_id"])
            and binding.instance_id == UUID(info["instance_id"])
        )
        row = _required_record(
            db.get(ClientSession, binding.session_id, with_for_update=True)
        )
        _require(
            row
            and row.backend_id == deployment.provider.id
            and not row.revoked_at
            and row.expires_at > now
            and (handoff or str(row.id) == key)
        )
        binding = _required_record(
            db.get(Binding, owner, with_for_update=True, populate_existing=True)
        )
        if not handoff:
            conn = _required_record(
                db.get(
                    ClientConnection,
                    connection,
                    with_for_update=True,
                    populate_existing=True,
                )
            )
            _require(
                conn.owner_id == owner
                and conn.server_id == server
                and conn.token_digest
                and secrets.compare_digest(conn.token_digest, digest(token))
            )
        _require(
            binding.session_id == row.id
            and binding.expires_at > now
            and (
                not binding.remote_id
                or binding.verified_at + timedelta(seconds=150) > now
            )
        )
        state.update(owner=owner, session=row.id, user=row.user_id)
        if handoff:
            token = secrets.token_urlsafe(32)
            _connection(db, state)
            attached = db.get(ClientConnection, connection)
            _require(attached and not attached.token_digest)
            _required_record(attached).token_digest = digest(token)
            state["response"] = dict(
                client_session_id=str(row.id), client_session_token=token
            )
        else:
            state["profile"] = _required_record(conn).profile_id
        row.expires_at = binding.expires_at = _expiry(now)
