"""Common identity checks for GameSpy logins backed by partner issuers."""

import hashlib
from backends.services.account_grants import owns
import json
import re
import secrets

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Profiles, SubProfiles, Users
from backends.library.database.partner_auth import (
    PartnerAccount,
    PartnerProfile,
)
from backends.services.partner_auth import service
from backends.services.partner_auth.service import Resolved


def local_accounts():
    """Password flows must never match externally managed accounts."""
    return ~Users.id.in_(select(PartnerAccount.user_id))


def is_managed(db: Session, user_id: int) -> bool:
    return (
        db.scalar(
            select(PartnerAccount.user_id).where(PartnerAccount.user_id == user_id)
        )
        is not None
    )


def with_grant(
    db: Session,
    token: str,
    grant: str,
    game_name: str,
    partner_id: int | None = None,
    namespace_id: int | None = None,
) -> tuple[Users, Profiles, SubProfiles] | None:
    """Check the issuer binding after the device has verified the player."""

    from backends.services.client_sessions import persona

    selected = persona(db, partner_id, namespace_id)
    if selected:
        return provision(db, selected, game_name, None)
    if not grant:
        return None
    record = service.resolve(db, token, partner_id, namespace_id)
    if record is None or not owns(grant, record.partner_challenge):
        return None
    return provision(db, record, game_name, None)


def allows_title(db: Session, profile_id: int, game_name: str) -> bool:
    """Do not let a GP ticket bypass partner restrictions on another title."""
    link = db.scalar(
        select(PartnerProfile).where(PartnerProfile.profile_id == profile_id)
    )
    if link is None:
        return True
    return service.title_allowed(
        db, link.issuer, link.partner_id, link.namespace_id, game_name
    )


def _lock(db: Session, *identity: str | int) -> None:
    key = json.dumps(identity, separators=(",", ":")).encode()
    lock_id = int.from_bytes(
        hashlib.sha256(b"unispy:partner:" + key).digest()[:8], signed=True
    )
    db.execute(select(func.pg_advisory_xact_lock(lock_id)))


def _nick(value: str | None, fallback: str) -> str:
    if value and re.fullmatch(r"[A-Za-z0-9_.@+-]{1,30}", value):
        return value
    return fallback


def _bind(
    db: Session, record: Resolved, game_name: str, product_id: int | None
) -> tuple[Users, Profiles, SubProfiles] | None:
    account = (record.issuer, record.partnerid, record.partner_account_key)
    identity = (*account, record.namespaceid, record.partner_profile_key or "")
    _lock(db, *account)
    link = db.get(PartnerAccount, account)
    if link is None:
        # Provider metadata must never claim a pre-existing local email or password.
        user = Users(
            email=f"{secrets.token_hex(20)}@partner.invalid",
            account_grant="!partner:" + secrets.token_urlsafe(32),
            email_verified=False,
        )
        db.add(user)
        db.flush()
        db.add(
            PartnerAccount(
                issuer=record.issuer,
                partner_id=record.partnerid,
                account_key=record.partner_account_key,
                user_id=user.id,
            )
        )
        db.flush()
    else:
        user = db.get(Users, link.user_id)
        if not user or user.banned or user.deleted:
            return None
    binding = db.get(PartnerProfile, identity)
    if binding:
        profile = db.get(Profiles, binding.profile_id)
        if profile is None or profile.user_id != user.id:
            return None
        sub = db.scalar(
            select(SubProfiles).filter_by(
                profile_id=profile.id,
                namespace_id=record.namespaceid,
                partner_id=record.partnerid,
            )
        )
        if sub is None:
            return None
    else:
        fallback = "p" + secrets.token_hex(9)
        nick = _nick(record.nick or record.uniquenick, fallback)
        unique = _nick(record.uniquenick, nick)
        for name in sorted({nick.lower(), unique.lower()}):
            _lock(db, "name", name)
        if db.scalar(
            select(Profiles.id).where(func.lower(Profiles.nick) == nick.lower())
        ):
            nick = fallback
        if db.scalar(
            select(SubProfiles.id).where(
                SubProfiles.namespace_id == record.namespaceid,
                func.lower(SubProfiles.unique_nick) == unique.lower(),
            )
        ):
            unique = fallback
        profile = Profiles(user_id=user.id, nick=nick)
        db.add(profile)
        db.flush()
        db.add(
            PartnerProfile(
                issuer=record.issuer,
                partner_id=record.partnerid,
                namespace_id=record.namespaceid,
                account_key=record.partner_account_key,
                profile_key=identity[-1],
                profile_id=profile.id,
            )
        )
        sub = SubProfiles(
            profile_id=profile.id,
            unique_nick=unique,
            namespace_id=record.namespaceid,
            partner_id=record.partnerid,
        )
        db.add(sub)
    if game_name:
        sub.game_name = game_name
    if product_id or sub.product_id is None:
        sub.product_id = product_id
    db.flush()
    return user, profile, sub


def provision(
    db: Session, resolved: Resolved, game_name: str, product_id: int | None
) -> tuple[Users, Profiles, SubProfiles] | None:
    """Called only after the protocol's proof succeeds. Account and persona keys are stable."""
    if not service.valid(resolved) or not service.title_allowed(
        db, resolved.issuer, resolved.partnerid, resolved.namespaceid, game_name
    ):
        return None
    try:
        with db.begin_nested():
            return _bind(db, resolved, game_name, product_id)
    except IntegrityError:
        # A persona belonging to a different account cannot be reassigned.
        return None
