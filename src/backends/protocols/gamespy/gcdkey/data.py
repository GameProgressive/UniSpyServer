"""Authoritative Keymaster state. Serialize competing claims on the issued key."""

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta
from ipaddress import IPv4Address
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from backends.library.database.gcdkey import GCDKey
from backends.library.database.gcdkey import GCDKeySession as Lease
from backends.protocols.gamespy.gcdkey.requests import PacketRequest
from core.contracts.base import ClientInfo
from core.contracts.gcdkey.requests import (
    Auth,
    Disconnect,
    KeepAlive,
    Reauth,
    Unavailable,
)
from core.contracts.gcdkey.results import REAUTH_SECONDS, Failure, Reply

SERVER_TTL = timedelta(seconds=120)
PROOF_TTL = timedelta(seconds=REAUTH_SECONDS)
RESPONSE = re.compile(r"[a-fA-F0-9]{72}")


class Challenger(BaseModel):
    ip: str
    port: int
    user_ip: int
    session_key: int
    challenge: str


def _valid(key: GCDKey, challenge: str, response: str, *, reauth: bool = False) -> bool:
    """Check the SDK's legacy proof against a server-provisioned product key."""
    if not RESPONSE.match(response) or response[:32].lower() != key.key_hash:
        return False
    nonce = int(response[32:40], 16) % 0xFFFF
    message = (
        f"{challenge}{nonce}{key.cd_key}"
        if reauth
        else f"{key.cd_key}{nonce}{challenge}"
    )
    expected = hashlib.md5(message.encode(), usedforsecurity=False).hexdigest()
    return hmac.compare_digest(expected, response[40:72].lower())


def _resolve(
    lease: Lease,
    key: GCDKey,
    pending: Challenger,
    now: datetime,
    *,
    owner_online: bool = False,
) -> Reply:
    lease.pending = lease.pending_until = lease.challenge_id = lease.frontend_id = None
    error: Failure | None = None
    if not key.enabled:
        error = "Invalid CD Key"
    elif owner_online:
        error = "CD Key in use"
    else:
        lease.owner_ip, lease.owner_port = pending.ip, pending.port
        lease.user_ip, lease.session_key = pending.user_ip, pending.session_key
        lease.expires_at = now + SERVER_TTL

    return Reply(
        ip=IPv4Address(pending.ip),
        port=pending.port,
        key_hash=key.key_hash,
        session_key=pending.session_key,
        error=error,
    )


def _auth(session: Session, info: ClientInfo, cmd: Auth, now: datetime) -> Reply:
    key_hash = cmd.response[:32].lower() if RESPONSE.match(cmd.response) else ""

    def reply(error: Failure | None = None) -> Reply:
        return Reply(
            ip=IPv4Address(info.client_ip),
            port=info.client_port,
            key_hash=key_hash,
            session_key=cmd.session_key,
            error=error,
        )

    if not key_hash:
        return reply("Bad Response")
    # A product-specific denial takes precedence over a global catalog grant.
    key = session.scalar(
        select(GCDKey)
        .where(GCDKey.product_id.in_((cmd.product_id, -1)), GCDKey.key_hash == key_hash)
        .order_by(GCDKey.product_id.desc())
        .limit(1)
        .with_for_update()
    )
    if key is None or not key.enabled:
        return reply("Invalid CD Key")
    if not _valid(key, cmd.challenge, cmd.response):
        return reply("Bad Response")

    lease = session.get(Lease, (key.id, cmd.product_id), with_for_update=True)
    source = (info.client_ip, info.client_port, cmd.user_ip, cmd.session_key)
    if lease is None:
        lease = Lease(key_id=key.id, product_id=cmd.product_id)
        session.add(lease)
    elif lease.expires_at > now or lease.pending is not None:
        if source == (
            lease.owner_ip,
            lease.owner_port,
            lease.user_ip,
            lease.session_key,
        ):
            lease.expires_at = now + SERVER_TTL
            return reply()
        if lease.pending is None:
            pending = Challenger(
                ip=info.client_ip,
                port=info.client_port,
                user_ip=cmd.user_ip,
                session_key=cmd.session_key,
                challenge=secrets.token_hex(16),
            )
            lease.pending = pending.model_dump()
            lease.frontend_id = info.server_id
            lease.pending_until = now + PROOF_TTL
            lease.challenge_id = secrets.randbelow(0x7FFFFFFF) + 1
        else:
            pending = Challenger.model_validate(lease.pending)
            if source != (
                pending.ip,
                pending.port,
                pending.user_ip,
                pending.session_key,
            ):
                return reply("CD Key in use")
            if lease.pending_until is not None and lease.pending_until <= now:
                return _resolve(lease, key, pending, now)
        assert lease.challenge_id is not None
        return Reply(
            ip=IPv4Address(lease.owner_ip),
            port=lease.owner_port,
            key_hash=key_hash,
            session_key=lease.challenge_id,
            challenge=pending.challenge,
        )

    lease.owner_ip, lease.owner_port, lease.user_ip, lease.session_key = source
    lease.expires_at = now + SERVER_TTL
    return reply()


def process(session: Session, request: PacketRequest, now: datetime) -> Reply | None:
    cmd, info = request.data, request.info
    if isinstance(cmd, Auth):
        return _auth(session, info, cmd, now)
    owner = (Lease.owner_ip == info.client_ip, Lease.owner_port == info.client_port)
    if isinstance(cmd, KeepAlive):
        session.execute(
            update(Lease)
            .where(*owner, Lease.expires_at > now)
            .values(expires_at=now + SERVER_TTL)
        )
        return None

    query = (
        select(Lease, GCDKey)
        .join(GCDKey, GCDKey.id == Lease.key_id)
        .where(*owner)
        .with_for_update(of=Lease)
    )
    if isinstance(cmd, Disconnect):
        query = query.where(
            Lease.product_id == cmd.product_id,
            Lease.user_ip == cmd.user_ip,
            GCDKey.key_hash == cmd.key_hash,
        )
    else:
        query = query.where(Lease.challenge_id == cmd.session_key)
    row = session.execute(query).first()
    if row is None:
        return None
    lease, key = row
    if lease.pending is None:
        if isinstance(cmd, Disconnect):
            session.delete(lease)
        return None
    pending = Challenger.model_validate(lease.pending)
    if isinstance(cmd, (Disconnect, Unavailable)) or (
        lease.pending_until is not None and lease.pending_until <= now
    ):
        return _resolve(lease, key, pending, now)
    # The SDK immediately acknowledges ison before obtaining the real proof.
    if not isinstance(cmd, Reauth) or cmd.proof == "0":
        return None
    valid = _valid(key, pending.challenge, cmd.proof, reauth=True)
    return _resolve(lease, key, pending, now, owner_online=valid)


def expire(session: Session, frontend_id: UUID, now: datetime) -> list[Reply]:
    """Only the UDP listener that received the claim sends its timeout reply."""
    # Bound stale claims if a discarded frontend never polls under its old ID.
    session.execute(
        delete(Lease).where(
            Lease.expires_at <= now,
            or_(Lease.pending_until.is_(None), Lease.pending_until <= now - SERVER_TTL),
        )
    )
    rows = session.execute(
        select(Lease, GCDKey)
        .join(GCDKey, GCDKey.id == Lease.key_id)
        .where(Lease.frontend_id == frontend_id, Lease.pending_until <= now)
        .limit(256)
        .with_for_update(of=Lease, skip_locked=True)
    )
    return [
        _resolve(lease, key, Challenger.model_validate(lease.pending), now)
        for lease, key in rows
    ]
