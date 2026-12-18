import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime
from decimal import Decimal
from itertools import batched

from sqlalchemy import Numeric, case, delete, func, select
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Games,
    Profiles,
    SakeStorage,
    SubProfiles,
    Users,
    WebSession,
)
from backends.library.database.sake import SakeRating, SakeTablePolicy
from backends.protocols.gamespy.partner import allows_title, local_accounts
from backends.protocols.gamespy.presence_connection_manager.tickets import resolve
from backends.services import game_auth
from core.contracts.web_services.sake.enums import SakeCode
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
    if not game_auth.allows_password(password):
        return False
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

    return result is not None


def authenticate_profile(
    nick: str,
    namespace_id: int,
    partner_id: int,
    email: str,
    password: str,
    cdkey: str | None,
    session: Session,
) -> tuple[int, int, str, str, str] | None:

    if not password or not game_auth.allows_password(password):
        return None
    row = (
        session.query(Users, Profiles, SubProfiles)
        .select_from(Users)
        .join(Profiles, Profiles.user_id == Users.id)
        .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
        .where(
            Profiles.nick == nick,
            local_accounts(),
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


def get_info_by_uniquenick(
    uniquenick: str, namespace_id: int, session: Session, password: str, partner_id: int
) -> tuple[int, int, str, str, str | None] | None:
    """
    return [user_id,profile_id,profile_nick,unique_nick,cdkey_hash]
    """

    if not game_auth.allows_password(password):
        return None
    result = (
        session.query(Users, Profiles, SubProfiles)
        .join(Users, Users.id == Profiles.user_id)
        .join(SubProfiles, SubProfiles.profile_id == Profiles.id)
        .where(
            SubProfiles.unique_nick == uniquenick,
            SubProfiles.partner_id == partner_id,
            Users.password == password,
            local_accounts(),
            Users.deleted.is_(False),
            Users.banned.is_(False),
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
    match = session.execute(
        select(WebSession.profile_id, Games.game_name)
        .join(Profiles, Profiles.id == WebSession.profile_id)
        .join(Users, Users.id == Profiles.user_id)
        .join(Games, Games.game_id == WebSession.game_id)
        .where(
            Users.banned.is_(False),
            Users.deleted.is_(False),
            Games.disabled.is_(False),
            WebSession.digest == token_digest(token),
            WebSession.game_id == game_id,
            WebSession.expires_at > func.now(),
        )
    ).one_or_none()
    if match is None or not allows_title(session, match[0], match[1]):
        return None
    return match[0]


def _owner(session: Session, req) -> int:
    """Accept a GP ticket with its game secret or a game-bound web session."""
    game = session.get(Games, req.game_id)
    if game is None or game.disabled:
        raise SakeException(SakeCode.SERVICE_DISABLED.value, req.command_name)
    ticket = req.str_mapping.get("loginTicket")
    tokens = [
        value
        for key, value in (req.raw_request.headers or {}).items()
        if key.lower() == "sessiontoken"
    ]
    if ticket and not tokens and ticket == req.login_ticket:
        if (
            not game.secret_key
            or not req.secret_key
            or not hmac.compare_digest(
                game.secret_key.encode(), req.secret_key.encode()
            )
        ):
            raise SakeException(SakeCode.SECRET_KEY_INVALID.value, req.command_name)
        profile_id = resolve(ticket, session)
        owner = session.scalar(
            select(Profiles.id)
            .join(Users)
            .where(
                Profiles.id == profile_id,
                Users.banned.is_(False),
                Users.deleted.is_(False),
            )
        )
    elif not ticket and tokens == [req.login_ticket]:
        owner = profile_for(session, req.game_id, req.login_ticket)
    else:
        owner = None
    if owner is None or (ticket and not allows_title(session, owner, game.game_name)):
        raise SakeException(SakeCode.LOGIN_TICKET_INVALID.value, req.command_name)
    return owner


def allow_owner_update(session: Session, game: int, table: str) -> bool:
    policy = session.get(SakeTablePolicy, (game, table))
    return policy is None or policy.owner_update


def _table_rows(session, req):
    return session.query(SakeStorage).filter_by(
        game_id=req.game_id, table_id=req.table_id
    )


def _readable(session, req, owner):
    policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
    rows = _table_rows(session, req)
    if policy and policy.public_read:
        return rows.filter(SakeStorage.owner_id.is_not(None))
    return rows.filter_by(owner_id=owner)


_RATING_NAMES = {"num_ratings", "average_rating", "my_rating"}
_SYSTEM_FIELDS = _RATING_NAMES | {"recordid", "ownerid", "row"}


def _column(name, owner):
    # Request-supplied field names are bound JSON keys, never SQL fragments.
    key = name.lower()
    if key == "recordid":
        return SakeStorage.id
    if key == "ownerid":
        return SakeStorage.owner_id
    if key in _RATING_NAMES:
        aggregate = {
            "num_ratings": func.count(SakeRating.rating),
            "average_rating": func.coalesce(func.avg(SakeRating.rating), 0),
            "my_rating": func.coalesce(
                func.max(SakeRating.rating).filter(SakeRating.profile_id == owner), -1
            ),
        }[key]
        return (
            select(aggregate)
            .where(SakeRating.record_id == SakeStorage.id)
            .scalar_subquery()
        )
    return SakeStorage.record[name]["value"]


def _filtered(session, req, owner):
    query = _readable(session, req, owner)
    condition = req.str_mapping.get("filter")
    if not condition:
        return query
    if not isinstance(condition, str) or len(condition) > 4096:
        raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
    for clause in re.split(r"(?i)\s+AND\s+", condition.strip()):
        match = re.fullmatch(
            r"([A-Za-z_][A-Za-z_0-9]*)\s*(>=|<=|!=|=|>|<)\s*(-?\d+(?:\.\d+)?|'[^']*')",
            clause,
        )
        if not match:
            raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
        name, op, literal = match.groups()
        field = _column(name, owner)
        if name.lower() == "row":
            raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
        if literal.startswith("'"):
            if name.lower() in _SYSTEM_FIELDS:
                raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
            field, value = field.astext, literal[1:-1]
        else:
            if name.lower() not in _SYSTEM_FIELDS:
                field = case(
                    (func.jsonb_typeof(field) == "number", field.astext.cast(Numeric)),
                    (
                        SakeStorage.record[name]["type"].astext == "byteValue",
                        field.astext.cast(Numeric),
                    ),
                )
            value = Decimal(literal)
        query = query.where(field.op(op)(value))
    return query


def count_for_record(session, req):
    return _filtered(session, req, _owner(session, req)).count()


def _project(session, req, rows, owner, fields, offset=0):
    # Keep only projected values, including when the table stores large blobs.
    # Bound XML expansion, accounting for the longest escaped XML entity.
    result = []
    remaining = 32 * 1024**2
    use_ratings = any(key.lower() in _RATING_NAMES for key in fields)
    if use_ratings:
        policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
        if policy and not policy.rateable:
            raise SakeException(SakeCode.FIELD_NOT_FOUND.value, req.command_name)
    for batch in batched(rows.yield_per(64), 64):
        if len(result) + len(batch) > 100_000:
            raise SakeException(SakeCode.DATABASE_UNAVAILABLE.value, req.command_name)
        ratings = _ratings(session, batch, owner) if use_ratings else {}
        for row in batch:
            projected = _project_row(
                row, ratings, fields, req, offset + len(result) + 1
            )
            remaining -= sum(
                128 + 6 * len(str(projected[key]["value"]).encode()) for key in fields
            )
            if remaining < 0:
                raise SakeException(
                    SakeCode.DATABASE_UNAVAILABLE.value, req.command_name
                )
            result.append(projected)
    return result


def _ratings(session, rows, owner):
    ratings = {}
    summary = (
        select(
            SakeRating.record_id,
            func.count(),
            func.avg(SakeRating.rating),
            func.max(SakeRating.rating).filter(SakeRating.profile_id == owner),
        )
        .where(SakeRating.record_id.in_([row.id for row in rows]))
        .group_by(SakeRating.record_id)
    )
    for rid, count, average, mine in session.execute(summary):
        ratings[rid] = (count, float(average), -1 if mine is None else mine)
    return ratings


def _project_row(row, ratings, fields, req, index):
    count, average, mine = ratings.get(row.id, (0, 0.0, -1))
    record = {key.lower(): value for key, value in row.record.items()}
    record.update(
        {
            "recordid": {"type": "intValue", "value": row.id},
            "ownerid": {"type": "intValue", "value": row.owner_id},
            "num_ratings": {"type": "intValue", "value": count},
            "average_rating": {"type": "floatValue", "value": average},
            "my_rating": {"type": "intValue", "value": mine},
        }
    )
    if hasattr(req, "offset"):
        record["row"] = {"type": "intValue", "value": index}
    try:
        return {key: record[key.lower()] for key in fields}
    except KeyError as ex:
        raise SakeException(SakeCode.FIELD_NOT_FOUND.value, req.command_name) from ex


def search_for_record(session, req):
    owner = _owner(session, req)
    rows = _filtered(session, req, owner)
    if req.owner_ids:
        rows = rows.filter(SakeStorage.owner_id.in_(req.owner_ids))
    if req.sort:
        for term in req.sort.split(","):
            match = re.fullmatch(
                r"([A-Za-z_][A-Za-z_0-9]*)(?:\s+(asc|desc))?",
                term.strip(),
                re.IGNORECASE,
            )
            if not match:
                raise SakeException(SakeCode.SORT_INVALID.value, req.command_name)
            name, direction = match.groups()
            field = _column(name, owner)
            rows = rows.order_by(
                field.desc() if (direction or "").lower() == "desc" else field.asc()
            )
    offset = max(0, int(req.offset))
    rows = rows.order_by(SakeStorage.id).offset(offset).limit(max(0, req.max_value))
    return _project(session, req, rows, owner, req.fields, offset)


def get_my_records(session, req):
    owner = _owner(session, req)
    rows = _table_rows(session, req).filter_by(owner_id=owner).order_by(SakeStorage.id)
    return _project(session, req, rows, owner, req.fields)


def get_specific_records(session, req):
    owner = _owner(session, req)
    ids = [int(i) for i in req.record_ids["int"]]
    rows = (
        _readable(session, req, owner)
        .filter(SakeStorage.id.in_(ids))
        .order_by(SakeStorage.id)
    )
    result = _project(session, req, rows, owner, req.fields["string"])
    if not result:
        raise SakeException(SakeCode.RECORD_NOT_FOUND.value, req.command_name)
    return result


def get_random_records(session, req):
    owner = _owner(session, req)
    # The native SAKEGetRandomRecordOutput has space for one record only.
    rows = _filtered(session, req, owner).order_by(func.random()).limit(1)
    return _project(session, req, rows, owner, req.fields)


def get_record_limit(session, req):
    owner = _owner(session, req)
    policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
    count = _table_rows(session, req).filter_by(owner_id=owner).count()
    return (policy.limit_per_owner if policy else 0, count)


def rate_record(session, req):
    owner = _owner(session, req)
    policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
    if policy and not policy.rateable:
        raise SakeException(SakeCode.NOT_RATABLE.value, req.command_name)
    # Serialize votes against deletes and return a summary including this vote.
    row = (
        _table_rows(session, req)
        .filter_by(id=int(req.record_id))
        .with_for_update()
        .first()
    )
    if row is None:
        raise SakeException(SakeCode.RECORD_NOT_FOUND.value, req.command_name)
    if row.owner_id != owner and not (
        policy and policy.public_read and row.owner_id is not None
    ):
        raise SakeException(SakeCode.NO_PERMISSION.value, req.command_name)
    if session.get(SakeRating, (row.id, owner)) is not None:
        raise SakeException(SakeCode.ALREADY_RATED.value, req.command_name)
    session.add(SakeRating(record_id=row.id, profile_id=owner, rating=int(req.rating)))
    session.flush()
    return session.execute(
        select(func.count(), func.avg(SakeRating.rating)).where(
            SakeRating.record_id == row.id
        )
    ).one()


def _validate_fields(req):
    seen = set()
    for key in req.records:
        if (
            not key
            or len(key) > 255
            or key.lower() in _SYSTEM_FIELDS
            or key.lower() in seen
        ):
            raise SakeException(SakeCode.FIELD_NOT_FOUND.value, req.command_name)
        seen.add(key.lower())


def create_records(session, req):
    owner = _owner(session, req)
    policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
    if policy:
        if not policy.allow_create:
            raise SakeException(SakeCode.NO_PERMISSION.value, req.command_name)
        if policy.limit_per_owner:
            # Lock even when no records exist yet so two first inserts cannot exceed the quota.
            session.execute(
                select(Profiles.id).where(Profiles.id == owner).with_for_update()
            )
            if (
                _table_rows(session, req).filter_by(owner_id=owner).count()
                >= policy.limit_per_owner
            ):
                raise SakeException(
                    SakeCode.RECORD_LIMIT_REACHED.value, req.command_name
                )
    _validate_fields(req)
    row = SakeStorage(
        table_id=req.table_id, record=req.records, game_id=req.game_id, owner_id=owner
    )
    session.add(row)
    session.flush()
    return row.id


def _editable(session, req, deleting=False):
    owner = _owner(session, req)
    policy = session.get(SakeTablePolicy, (req.game_id, req.table_id))
    if policy and not (policy.owner_delete if deleting else policy.owner_update):
        raise SakeException(SakeCode.NO_PERMISSION.value, req.command_name)
    row = (
        _table_rows(session, req)
        .filter_by(id=int(req.record_id))
        .with_for_update()
        .first()
    )
    if row is None:
        raise SakeException(SakeCode.RECORD_NOT_FOUND.value, req.command_name)
    if row.owner_id != owner:
        raise SakeException(SakeCode.NOT_OWNED.value, req.command_name)
    if row.lock_until and row.lock_until > datetime.now(UTC):
        raise SakeException(SakeCode.RECORD_LOCKED.value, req.command_name)
    return row


def update_record(session, req):
    row = _editable(session, req)
    _validate_fields(req)
    record = dict(row.record)
    existing = {field.lower(): field for field in record}
    for name, item in req.records.items():
        key = existing.get(name.lower(), name)
        if key in record and record[key]["type"] != item["type"]:
            raise SakeException(SakeCode.FIELD_TYPE_INVALID.value, req.command_name)
        record[key] = item
    row.record = record
    return row.id


def delete_record(session, req):
    session.delete(_editable(session, req, deleting=True))


def insert(session: Session, record: object) -> None:
    session.add(record)
    session.flush()


def game_by_id(session: Session, game_id: int):
    from backends.library.database.pg_orm import Games

    return session.get(Games, game_id)


def account_taken(session: Session, email, nick, namespace, partner) -> bool:
    return bool(
        session.query(Users).filter_by(email=email).first()
        or session.query(SubProfiles)
        .filter_by(unique_nick=nick, namespace_id=namespace, partner_id=partner)
        .first()
    )
