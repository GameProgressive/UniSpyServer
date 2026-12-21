"""PostgreSQL NAS storage. The HTTP router owns the request transaction."""

import secrets
from datetime import timedelta

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.partner_auth import PartnerToken
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcNasAccounts,
    DwcNasLogins,
    DwcNasProfiles,
)
from backends.services.account_grants import owns
from backends.services.partner_auth.wire import opaque_token_hash
from core.settings import runtime_options

MAX_USER_ID = 1 << 43


def _require_password() -> bool:
    return runtime_options.get(
        "UNISPY_NAS_REQUIRE_PASSWORD", "1"
    ).strip().lower() not in {
        "0",
        "false",
        "off",
        "no",
    }


def grant_envelope(db: Session, userid: int) -> str:
    if not 0 < userid < MAX_USER_ID:
        return ""
    value = db.scalar(
        sa.select(DwcNasAccounts.grant_envelope).where(DwcNasAccounts.userid == userid)
    )
    return value or ""


def create_account(db: Session, password: str, envelope: str) -> int | None:
    salt = digest = None
    if _require_password():
        if not password or not envelope:
            return None
        salt, digest = envelope, password
    for _ in range(8):
        userid = secrets.randbelow(MAX_USER_ID - 1) + 1
        if db.scalar(
            pg.insert(DwcNasAccounts)
            .values(
                {
                    "userid": sa.bindparam("userid"),
                    "grant_envelope": sa.bindparam("salt"),
                    "account_grant": sa.bindparam("digest"),
                }
            )
            .on_conflict_do_nothing()
            .returning(DwcNasAccounts.userid)
            .execution_options(dml_strategy="orm"),
            {"userid": userid, "salt": salt, "digest": digest},
        ):
            return userid
    return None


def authenticate(db: Session, userid: int, password: str) -> bool:
    row = db.execute(
        sa.select(DwcNasAccounts.grant_envelope, DwcNasAccounts.account_grant)
        .select_from(DwcNasAccounts)
        .where(DwcNasAccounts.userid == sa.bindparam("userid"))
        .with_for_update(read=True),
        {"userid": userid},
    ).one_or_none()
    if row is None:
        return False
    if row.grant_envelope is None:
        return not _require_password()
    # Never silently downgrade an account created in password-required mode.
    return owns(password, row.account_grant)


def save_profile(db: Session, userid: int, fields: dict[str, str]) -> None:
    # DWC consoles frequently omit fields on subsequent login attempts.
    values = {
        key: fields.get(key) or None
        for key in (
            "gsbrcd",
            "macadr",
            "apinfo",
            "csnum",
            "cfc",
            "bssid",
            "birth",
            "region",
            "sdkver",
            "makercd",
            "unitcd",
            "lang",
            "devtime",
            "devname",
            "ingamesn",
        )
    }
    values["ingamesn"] = values["ingamesn"] or values["devname"]
    incoming = pg.insert(DwcNasProfiles).values(
        {
            "userid": sa.bindparam("userid"),
            "gsbrcd": sa.bindparam("gsbrcd"),
            "macadr": sa.bindparam("macadr"),
            "apinfo": sa.bindparam("apinfo"),
            "csnum": sa.bindparam("csnum"),
            "cfc": sa.bindparam("cfc"),
            "bssid": sa.bindparam("bssid"),
            "birth": sa.bindparam("birth"),
            "region": sa.bindparam("region"),
            "sdkver": sa.bindparam("sdkver"),
            "makercd": sa.bindparam("makercd"),
            "unitcd": sa.bindparam("unitcd"),
            "lang": sa.bindparam("lang"),
            "devtime": sa.bindparam("devtime"),
            "devname": sa.bindparam("devname"),
            "ingamesn": sa.bindparam("ingamesn"),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=["userid", "gsbrcd"],
            set_={
                "macadr": sa.func.coalesce(
                    incoming.excluded.macadr, DwcNasProfiles.macadr
                ),
                "apinfo": sa.func.coalesce(
                    incoming.excluded.apinfo, DwcNasProfiles.apinfo
                ),
                "csnum": sa.func.coalesce(
                    incoming.excluded.csnum, DwcNasProfiles.csnum
                ),
                "cfc": sa.func.coalesce(incoming.excluded.cfc, DwcNasProfiles.cfc),
                "bssid": sa.func.coalesce(
                    incoming.excluded.bssid, DwcNasProfiles.bssid
                ),
                "birth": sa.func.coalesce(
                    incoming.excluded.birth, DwcNasProfiles.birth
                ),
                "region": sa.func.coalesce(
                    incoming.excluded.region, DwcNasProfiles.region
                ),
                "sdkver": sa.func.coalesce(
                    incoming.excluded.sdkver, DwcNasProfiles.sdkver
                ),
                "makercd": sa.func.coalesce(
                    incoming.excluded.makercd, DwcNasProfiles.makercd
                ),
                "unitcd": sa.func.coalesce(
                    incoming.excluded.unitcd, DwcNasProfiles.unitcd
                ),
                "lang": sa.func.coalesce(incoming.excluded.lang, DwcNasProfiles.lang),
                "devtime": sa.func.coalesce(
                    incoming.excluded.devtime, DwcNasProfiles.devtime
                ),
                "devname": sa.func.coalesce(
                    incoming.excluded.devname, DwcNasProfiles.devname
                ),
                "ingamesn": sa.func.coalesce(
                    incoming.excluded.ingamesn, DwcNasProfiles.ingamesn
                ),
                "updated_at": sa.func.current_timestamp(),
            },
        ).execution_options(dml_strategy="orm"),
        {**values, "userid": userid},
    )


def retention() -> timedelta | None:
    seconds = int(runtime_options.get("UNISPY_NAS_LOGIN_RETENTION_SECS", "3600"))
    if not 0 <= seconds <= 2**31 - 1:
        raise ValueError("Invalid NAS login retention")
    return timedelta(seconds=seconds) if seconds else None


def cleanup_logins(db: Session, age: timedelta) -> None:
    # Bound maintenance per request and avoid blocking concurrent login workers.
    # Expired grant hashes are kept at least as long as the associated NAS login.
    stale_cte = (
        sa.select(DwcNasLogins.token_hash)
        .select_from(DwcNasLogins)
        .where(
            sa.and_(
                (
                    DwcNasLogins.issued_at
                    < (
                        sa.func.current_timestamp()
                        - sa.bindparam("age", type_=pg.INTERVAL)
                    )
                ),
                sa.not_(
                    sa.select(sa.literal(1))
                    .select_from(PartnerToken)
                    .where(
                        sa.and_(
                            (PartnerToken.token_hash == DwcNasLogins.token_hash),
                            (
                                PartnerToken.expires_at
                                > sa.extract("epoch", sa.func.current_timestamp())
                            ),
                        )
                    )
                    .exists()
                ),
            )
        )
        .order_by(DwcNasLogins.issued_at)
        .limit(sa.literal(64))
        .with_for_update(skip_locked=True)
        .cte("stale")
    )
    s_ref = stale_cte.alias("s")
    removed_cte = (
        sa.delete(DwcNasLogins)
        .where(DwcNasLogins.token_hash == s_ref.c.token_hash)
        .returning(DwcNasLogins.token_hash, DwcNasLogins.gsbrcd)
        .execution_options(synchronize_session=False)
        .cte("removed")
    )
    r_ref = removed_cte.alias("r")
    db.execute(
        sa.delete(PartnerToken)
        .where(
            sa.and_(
                r_ref.c.gsbrcd.is_not(None),
                (PartnerToken.token_hash == r_ref.c.token_hash),
                (
                    PartnerToken.expires_at
                    <= sa.extract("epoch", sa.func.current_timestamp())
                ),
            )
        )
        .execution_options(synchronize_session=False),
        {"age": age},
    )


def save_login(
    db: Session,
    token: str,
    userid: int,
    gamecd: str,
    gsbrcd: str | None,
    profileid: int,
    client_ip: str,
    devtime: str | None,
    login_day: int | None,
) -> None:
    age = retention()
    if age is not None:
        cleanup_logins(db, age)
    db.execute(
        pg.insert(DwcNasLogins)
        .values(
            {
                "token_hash": sa.bindparam("token_hash"),
                "userid": sa.bindparam("userid"),
                "gamecd": sa.bindparam("gamecd"),
                "gsbrcd": sa.bindparam("gsbrcd"),
                "profileid": sa.bindparam("profileid"),
                "ip_address": sa.bindparam("ip_address"),
                "devtime": sa.bindparam("devtime"),
                "login_day": sa.bindparam("login_day"),
            }
        )
        .execution_options(dml_strategy="orm"),
        {
            "token_hash": opaque_token_hash(token),
            "userid": userid,
            "gamecd": gamecd,
            "gsbrcd": gsbrcd,
            "profileid": profileid,
            "ip_address": client_ip.partition("%")[0],
            "devtime": devtime,
            "login_day": login_day,
        },
    )


def login_day(db: Session, token: str) -> int | None:
    """Return the console day of year for DLS1 token-date selection during retention."""
    age = retention()
    return db.scalar(
        sa.select(DwcNasLogins.login_day)
        .select_from(DwcNasLogins)
        .where(
            sa.and_(
                (DwcNasLogins.token_hash == sa.bindparam("token_hash")),
                sa.or_(
                    sa.bindparam("unlimited"),
                    (
                        DwcNasLogins.issued_at
                        >= (
                            sa.func.current_timestamp()
                            - sa.bindparam("age", type_=pg.INTERVAL)
                        )
                    ),
                ),
            )
        ),
        {
            "token_hash": opaque_token_hash(token),
            "age": age or timedelta(0),
            "unlimited": age is None,
        },
    )
