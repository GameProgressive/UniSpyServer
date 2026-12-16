"""PostgreSQL NAS storage. The HTTP router owns the request transaction."""

from core.settings import runtime_options
import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.services.partner_auth.wire import opaque_token_hash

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


def _password_digest(password: str, salt: bytes) -> bytes | None:
    if not password.strip() or "\x00" in password or "\ufffd" in password:
        return None
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def create_account(db: Session, password: str) -> int | None:
    salt = digest = None
    if _require_password():
        salt = secrets.token_bytes(16)
        digest = _password_digest(password, salt)
        if digest is None:
            return None
    for _ in range(8):
        userid = secrets.randbelow(MAX_USER_ID - 1) + 1
        if db.scalar(
            text(
                "INSERT INTO dwc.nas_accounts (userid, password_salt, password_hash) "
                "VALUES (:userid, :salt, :digest) "
                "ON CONFLICT DO NOTHING RETURNING userid"
            ),
            {"userid": userid, "salt": salt, "digest": digest},
        ):
            return userid
    return None


def authenticate(db: Session, userid: int, password: str) -> bool:
    row = db.execute(
        text(
            "SELECT password_salt, password_hash FROM dwc.nas_accounts "
            "WHERE userid = :userid FOR SHARE"
        ),
        {"userid": userid},
    ).one_or_none()
    if row is None:
        return False
    if row.password_salt is None:
        return not _require_password()
    # Never silently downgrade an account created in password-required mode.
    candidate = _password_digest(password, bytes(row.password_salt))
    return candidate is not None and secrets.compare_digest(
        candidate, bytes(row.password_hash)
    )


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
    db.execute(
        text("""
            INSERT INTO dwc.nas_profiles AS p (
                userid, gsbrcd, macadr, apinfo, csnum, cfc, bssid, birth,
                region, sdkver, makercd, unitcd, lang, devtime, devname, ingamesn
            ) VALUES (
                :userid, :gsbrcd, :macadr, :apinfo, :csnum, :cfc, :bssid, :birth,
                :region, :sdkver, :makercd, :unitcd, :lang, :devtime, :devname, :ingamesn
            )
            ON CONFLICT (userid, gsbrcd) DO UPDATE SET
                macadr = COALESCE(EXCLUDED.macadr, p.macadr),
                apinfo = COALESCE(EXCLUDED.apinfo, p.apinfo),
                csnum = COALESCE(EXCLUDED.csnum, p.csnum),
                cfc = COALESCE(EXCLUDED.cfc, p.cfc),
                bssid = COALESCE(EXCLUDED.bssid, p.bssid),
                birth = COALESCE(EXCLUDED.birth, p.birth),
                region = COALESCE(EXCLUDED.region, p.region),
                sdkver = COALESCE(EXCLUDED.sdkver, p.sdkver),
                makercd = COALESCE(EXCLUDED.makercd, p.makercd),
                unitcd = COALESCE(EXCLUDED.unitcd, p.unitcd),
                lang = COALESCE(EXCLUDED.lang, p.lang),
                devtime = COALESCE(EXCLUDED.devtime, p.devtime),
                devname = COALESCE(EXCLUDED.devname, p.devname),
                ingamesn = COALESCE(EXCLUDED.ingamesn, p.ingamesn),
                updated_at = CURRENT_TIMESTAMP
        """),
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
    db.execute(
        text("""
            WITH stale AS (
                SELECT l.token_hash FROM dwc.nas_logins l
                WHERE l.issued_at < CURRENT_TIMESTAMP - :age
                AND NOT EXISTS (
                    SELECT 1 FROM common.partner_tokens t
                    WHERE t.token_hash = l.token_hash
                    AND t.expires_at > EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)
                )
                ORDER BY l.issued_at LIMIT 64 FOR UPDATE SKIP LOCKED
            ), removed AS (
                DELETE FROM dwc.nas_logins l USING stale s WHERE l.token_hash = s.token_hash
                RETURNING l.token_hash, l.gsbrcd
            )
            DELETE FROM common.partner_tokens t USING removed r
            WHERE r.gsbrcd IS NOT NULL AND t.token_hash = r.token_hash
            AND t.expires_at <= EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)
        """),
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
) -> None:
    age = retention()
    if age is not None:
        cleanup_logins(db, age)
    db.execute(
        text("""
            INSERT INTO dwc.nas_logins (
                token_hash, userid, gamecd, gsbrcd, profileid, ip_address, devtime
            ) VALUES (
                :token_hash, :userid, :gamecd, :gsbrcd, :profileid, :ip_address, :devtime
            )
        """),
        {
            "token_hash": opaque_token_hash(token),
            "userid": userid,
            "gamecd": gamecd,
            "gsbrcd": gsbrcd,
            "profileid": profileid,
            "ip_address": client_ip.partition("%")[0],
            "devtime": devtime,
        },
    )


def login_devtime(db: Session, token: str) -> str | None:
    """Return the console clock for DLS1 token-date selection during retention."""
    age = retention()
    return db.scalar(
        text("""
            SELECT devtime FROM dwc.nas_logins WHERE token_hash = :token_hash
            AND (:unlimited OR issued_at >= CURRENT_TIMESTAMP - :age)
        """),
        {
            "token_hash": opaque_token_hash(token),
            "age": age or timedelta(0),
            "unlimited": age is None,
        },
    )
