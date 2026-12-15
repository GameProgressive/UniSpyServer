import hashlib
import hmac
import re
import secrets
from datetime import datetime, timezone

from sqlalchemy import Integer, delete, func, select
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Profiles,
    SakeStorage,
    SubProfiles,
    Users,
    WebSession,
)
from core.contracts.web_services.auth.exceptions import (
    AuthException,
)
from core.contracts.web_services.sake.exceptions import (
    SakeException,
)


def is_user_exist(
    uniquenick: str,
    cdkey: str,
    partner_id: int,
    namespace_id: int,
    email: str,
    password: str,
    session: Session,
) -> bool:
    result = (
        session.query(Profiles)
        .join(Users)
        .join(SubProfiles)
        .where(
            SubProfiles.unique_nick == uniquenick,
            SubProfiles.cd_key_enc == cdkey,
            SubProfiles.partner_id == partner_id,
            SubProfiles.namespace_id == namespace_id,
            Users.email == email,
            Users.password == password,
        )
        .first()
    )

    if result is None:
        return False
    else:
        return True

    if result is None:
        raise AuthException("No account exists with the provided email address.")


def authenticate_profile(
    nick: str,
    namespace_id: int,
    partner_id: int,
    email: str,
    password: str,
    cdkey: str | None,
    session: Session,
) -> tuple[int, int, str, str, str] | None:

    if not password:
        return None
    row = (
        session.query(Users, Profiles, SubProfiles)
        .select_from(Users)
        .join(Profiles, Profiles.user_id == Users.id)
        .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
        .where(
            Profiles.nick == nick,
            Users.email == email,
            Users.banned.is_(False),
            Users.deleted.is_(False),
            SubProfiles.namespace_id == namespace_id,
            SubProfiles.partner_id == partner_id,
        )
        .one_or_none()
    )
    if row is None:
        return None
    user, profile, sub = row
    if not hmac.compare_digest(user.password, password):
        return None
    if (sub.cd_key_enc or cdkey) and sub.cd_key_enc != cdkey:
        return None
    return (
        user.id,
        profile.id,
        profile.nick,
        sub.unique_nick or profile.nick,
        hashlib.md5((cdkey or "").encode()).hexdigest(),
    )


def get_info_by_authtoken(
    auth_token: str, session: Session
) -> tuple[int, int, str, str, str] | None:
    """
    return [user_id,profile_id,profile_nick,unique_nick,cdkey_hash]
    """

    result = (
        session.query(
            Users.id,
            Profiles.id,
            Profiles.nick,
            SubProfiles.unique_nick,
            SubProfiles.cd_key_enc,
        )
        .join(Profiles, Profiles.user_id == Users.id)
        .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
        .where(SubProfiles.auth_token == auth_token)
        .first()
    )
    if result is None:
        return None

    userid, profileid, nick, uniquenick, cd_key_enc = result
    assert isinstance(userid, int)
    assert isinstance(profileid, int)
    assert isinstance(nick, str)
    assert isinstance(uniquenick, str)
    assert isinstance(cd_key_enc, str)
    return (userid, profileid, nick, uniquenick, cd_key_enc)


def get_info_by_uniquenick(
    uniquenick: str, namespace_id: int, session: Session, password: str, partner_id: int
) -> tuple[int, int, str, str, str | None] | None:
    """
    return [user_id,profile_id,profile_nick,unique_nick,cdkey_hash]
    """

    result = (
        session.query(Users, Profiles, SubProfiles)
        .join(Users, Users.id == Profiles.user_id)
        .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
        .where(
            SubProfiles.unique_nick == uniquenick,
            SubProfiles.partner_id == partner_id,
            Users.password == password,
            SubProfiles.namespace_id == namespace_id,
        )
        .first()
    )

    if result is None:
        return None
    user: Users = result[0]
    profile: Profiles = result[1]
    subprofile: SubProfiles = result[2]
    assert isinstance(user.id, int)
    assert isinstance(profile.id, int)
    assert isinstance(profile.nick, str)
    assert isinstance(subprofile.unique_nick, str)
    assert isinstance(subprofile.cd_key_enc, str) or subprofile.cd_key_enc is None
    return (
        user.id,
        profile.id,
        profile.nick,
        subprofile.unique_nick,
        subprofile.cd_key_enc,
    )


# Web sessions and SAKE
def issue_session(session: Session, game_id: int | None, profile_id: int) -> str:
    token = secrets.token_hex(16)
    session.execute(delete(WebSession).where(WebSession.expires_at <= func.now()))
    session.add(
        WebSession(
            digest=token_digest(token), game_id=game_id or 0, profile_id=profile_id
        )
    )
    session.flush()
    return token


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def profile_for(session: Session, game_id: int, token: str) -> int | None:
    return session.scalar(
        select(WebSession.profile_id).where(
            WebSession.digest == token_digest(token),
            WebSession.game_id == game_id,
            WebSession.expires_at > func.now(),
        )
    )


def _owner(session, req):
    # Older GP requests carry loginTicket in the body. Isolate legacy rows
    # from web sessions, including when both ticket formats are supplied.
    if req.str_mapping.get("loginTicket") and not (req.raw_request.headers or {}).get(
        "SessionToken"
    ):
        return None, None
    owner = profile_for(session, req.game_id, req.login_ticket)
    if owner is None:
        raise SakeException("Invalid session", req.command_name)
    return req.game_id, owner


def _rows(session, req):
    game, owner = _owner(session, req)
    return session.query(SakeStorage).filter_by(
        table_id=req.table_id, game_id=game, owner_id=owner
    )


def _filtered(session, req):
    query = _rows(session, req)
    condition = req.str_mapping.get("filter")
    if not condition:
        return query
    for clause in re.split(r"(?i)\s+AND\s+", condition.strip()):
        match = re.fullmatch(
            r"([A-Za-z_][A-Za-z_0-9]*)\s*(>=|<=|!=|=|>|<)\s*(-?\d+|'[^']*')", clause
        )
        if not match:
            raise SakeException("Invalid filter", req.command_name)
        name, op, literal = match.groups()
        field = SakeStorage.record[name]["value"]
        if literal.startswith("'"):
            field, value = field.astext, literal[1:-1]
        else:
            field, value = field.cast(Integer), int(literal)
        query = query.where(field.op(op)(value))
    return query


def count_for_record(session, req):
    return _filtered(session, req).count()


def _project(row, req):
    fields = dict(row.record)
    fields["recordid"] = {"type": "intValue", "value": row.id}
    fields["ownerid"] = {"type": "intValue", "value": row.owner_id or 0}
    try:
        return {key: fields[key] for key in req.fields}
    except KeyError as ex:
        raise SakeException("Unknown record field", req.command_name) from ex


def search_for_record(session, req):
    rows = _filtered(session, req).order_by(SakeStorage.id)
    rows = rows.offset(max(0, int(req.offset))).limit(max(0, req.max_value))
    return [_project(row, req) for row in rows]


def get_my_records(session, req):
    return [_project(row, req) for row in _rows(session, req).order_by(SakeStorage.id)]


def create_records(session, req):
    game, owner = _owner(session, req)
    row = SakeStorage(
        table_id=req.table_id, record=req.records, game_id=game, owner_id=owner
    )
    session.add(row)
    session.flush()
    return row.id


def _editable(session, req):
    row = _rows(session, req).filter_by(id=int(req.record_id)).with_for_update().first()
    if row is None:
        raise SakeException("Record not found", req.command_name)
    if row.lock_until and row.lock_until > datetime.now(timezone.utc):
        raise SakeException("Record locked", req.command_name)
    return row


def update_record(session, req):
    row = _editable(session, req)
    row.record = {**row.record, **req.records}
    return row.id


def delete_record(session, req):
    session.delete(_editable(session, req))
