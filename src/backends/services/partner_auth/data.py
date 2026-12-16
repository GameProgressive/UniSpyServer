from sqlalchemy import text

from backends.library.database.engine import get_engine
from backends.library.database.expiry import prune


def claim_nonce(key: str, ttl: int) -> bool:
    # Commit separately so failed resolution cannot release a consumed nonce.
    with get_engine().begin() as db:
        prune(db, "common.partner_request_nonces")
        return bool(
            db.scalar(
                text("""INSERT INTO common.partner_request_nonces AS n(nonce_hash,expires_at)
            VALUES (:key, clock_timestamp()+make_interval(secs => :ttl))
            ON CONFLICT (nonce_hash) DO UPDATE SET expires_at=excluded.expires_at
            WHERE n.expires_at <= clock_timestamp() RETURNING true"""),
                {"key": key, "ttl": ttl},
            )
        )
