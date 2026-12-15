"""Resolve trusted identities independently of the consuming protocol."""

import hashlib
import re
import secrets
import string
import time
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backends.library.database.partner_auth import (
    Partner,
    PartnerKey,
    PartnerRule,
    PartnerToken,
)
from backends.services.partner_auth import wire
from core.contracts.partner_auth import ResolveRequest, ResolveResponse


class Resolved(ResolveResponse):
    issuer: str


def _rule(
    db: Session, issuer: str, partner_id: int, namespace_id: int
) -> PartnerRule | None:
    if not 0 <= partner_id < 2**31 or not 0 <= namespace_id < 2**31:
        return None
    return db.scalar(
        select(PartnerRule)
        .join(Partner)
        .where(
            Partner.issuer == issuer,
            Partner.enabled.is_(True),
            PartnerRule.enabled.is_(True),
            PartnerRule.partner_id == partner_id,
            PartnerRule.namespace_id == namespace_id,
        )
        .execution_options(populate_existing=True)
    )


def valid(record: Resolved) -> bool:
    persona = record.partner_profile_key
    return (
        record.expires_at > int(time.time())
        and 0 < len(record.partner_account_key.encode()) <= 128
        and "\0" not in record.partner_account_key
        and (
            not persona
            or (
                len(persona) <= 96
                and persona.isascii()
                and persona.isprintable()
                and " " not in persona
                and "\\" not in persona
            )
        )
        and len(record.partner_challenge.encode()) < 256
        and not re.search(r"[\x00-\x1f\x7f\\]", record.partner_challenge)
    )


def _prefix(issuer: str) -> str:
    # Bind Python-issued grants to a single authority, even across databases.
    return "uspy." + hashlib.sha256(issuer.encode()).hexdigest()[:24] + "."


def issue(
    db: Session,
    *,
    issuer: str,
    partner_id: int,
    namespace_id: int,
    account_key: str,
    profile_key: str | None = None,
    nick: str | None = None,
    uniquenick: str | None = None,
    email: str | None = None,
    compact: bool | Literal["fesl"] = False,
    ttl: int = 300,
) -> tuple[str, str]:
    """Call only after the issuer has authenticated the player. Never expose as a public route."""
    if (
        not 1 <= ttl <= 86400
        or issuer in {"sony_np", "facebook"}
        or not _rule(db, issuer, partner_id, namespace_id)
    ):
        raise ValueError("Invalid local partner grant")
    # Legacy DWC clients require a 32-character token and 8-character challenge.
    if compact == "fesl":
        alphabet = string.ascii_letters + string.digits
        token = "".join(secrets.choice(alphabet) for _ in range(32))
        challenge = "".join(secrets.choice(alphabet) for _ in range(16))
    elif compact:
        token = secrets.token_hex(16)
        challenge = secrets.token_hex(4)
    else:
        token = _prefix(issuer) + secrets.token_urlsafe(32)
        challenge = secrets.token_urlsafe(24)
    attrs = {
        "partner_account_key": account_key,
        "partner_profile_key": profile_key,
        "nick": nick,
        "uniquenick": uniquenick,
    }
    if email is not None:
        attrs["email"] = email
    expires_at = int(time.time()) + ttl
    digest = wire.opaque_token_hash(token)
    record = Resolved(
        issuer=issuer,
        partnerid=partner_id,
        namespaceid=namespace_id,
        partner_challenge=challenge,
        partner_account_key=account_key,
        partner_profile_key=profile_key,
        nick=nick,
        uniquenick=uniquenick,
        email=email,
        nonce="local",
        token_hash=digest,
        expires_at=expires_at,
    )
    if not valid(record) or any(
        v is not None and ("\0" in v or len(v) > 255) for v in attrs.values()
    ):
        raise ValueError("Invalid partner identity")
    db.add(
        PartnerToken(
            issuer=issuer,
            partner_id=partner_id,
            namespace_id=namespace_id,
            token_hash=digest,
            challenge=challenge,
            attributes=attrs,
            expires_at=expires_at,
        )
    )
    db.flush()
    return token, challenge


def revoke(db: Session, token: str) -> bool:
    grant = db.get(PartnerToken, wire.opaque_token_hash(token), with_for_update=True)
    if not grant or grant.revoked:
        return False
    grant.revoked = True
    return True


def public_keys(
    db: Session, issuer: str, purpose: Literal["request", "response"]
) -> list[wire.PublicKey]:
    def micros(value: datetime | None) -> int | None:
        return int(value.timestamp() * 1_000_000) if value is not None else None

    rows = db.scalars(
        select(PartnerKey)
        .join(Partner)
        .where(
            Partner.issuer == issuer,
            Partner.enabled.is_(True),
            PartnerKey.purpose == purpose,
            PartnerKey.enabled.is_(True),
        )
    )
    return [
        wire.PublicKey(
            k.key_id, k.public_key, micros(k.not_before), micros(k.not_after)
        )
        for k in rows
    ]


def _endpoint(db: Session, request: ResolveRequest) -> tuple[str, str] | None:
    """A placeholder product ID may narrow to one namespace. Never fan out a token."""
    routes = db.execute(
        select(
            Partner.issuer,
            Partner.resolver_url,
            PartnerRule.partner_id,
            PartnerRule.namespace_id,
        )
        .join(PartnerRule)
        .where(Partner.enabled.is_(True), PartnerRule.enabled.is_(True))
    ).all()
    pair = {
        (i, u)
        for i, u, p, n in routes
        if (p, n) == (request.partnerid, request.namespaceid)
    }
    namespace = {(i, u) for i, u, _, n in routes if n == request.namespaceid}
    matches = pair or namespace or {(i, u) for i, u, _, _ in routes}
    if len(matches) != 1:
        return None
    issuer, url = matches.pop()
    return (issuer, url) if url else None


def local_grant(
    db: Session, request: ResolveRequest, issuer: str | None = None
) -> Resolved | None:
    digest = wire.opaque_token_hash(request.authtoken)
    grant = db.get(PartnerToken, digest, populate_existing=True)
    if (
        not grant
        or grant.revoked
        or grant.expires_at <= int(time.time())
        or grant.issuer in {"sony_np", "facebook"}
        or (issuer is not None and issuer != grant.issuer)
        or not _rule(db, grant.issuer, grant.partner_id, grant.namespace_id)
    ):
        return None
    record = Resolved.model_validate(
        {
            **grant.attributes,
            "issuer": grant.issuer,
            "partnerid": grant.partner_id,
            "namespaceid": grant.namespace_id,
            "nonce": request.nonce,
            "token_hash": digest,
            "partner_challenge": grant.challenge,
            "expires_at": grant.expires_at,
        }
    )
    return record if valid(record) else None


def resolve(
    db: Session, token: str, partner_id: int | None, namespace_id: int | None
) -> Resolved | None:
    try:
        req = ResolveRequest(
            authtoken=token, partnerid=partner_id, namespaceid=namespace_id
        )
        # Known local grants, including expired and revoked ones, never fall through.
        if db.get(PartnerToken, wire.opaque_token_hash(token)):
            return local_grant(db, req)
        destination = _endpoint(db, req)
        if not destination:
            return None
        issuer, url = destination
        if token.startswith("uspy.") and not token.startswith(_prefix(issuer)):
            return None
        response = wire.resolve(url, req, public_keys(db, issuer, "response"))
        if not response or not _rule(
            db, issuer, response.partnerid, response.namespaceid
        ):
            return None
        record = Resolved(issuer=issuer, **response.model_dump())
        return record if valid(record) else None
    except ValueError:
        return None


def title_allowed(
    db: Session, issuer: str, partner_id: int, namespace_id: int, game_name: str
) -> bool:
    rule = _rule(db, issuer, partner_id, namespace_id)
    return rule is not None and (
        not rule.game_names
        or game_name.lower() in {name.lower() for name in rule.game_names}
    )
