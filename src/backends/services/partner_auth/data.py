import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.expiry import prune
from backends.library.database.protocols.common import CommonPartnerRequestNonces


def claim_nonce(key: str, ttl: int, db: Session) -> bool:
    prune(db, "common.partner_request_nonces")
    incoming = pg.insert(CommonPartnerRequestNonces).values(
        {
            "nonce_hash": key,
            "expires_at": (
                sa.func.clock_timestamp() + sa.func.make_interval(0, 0, 0, 0, 0, 0, ttl)
            ),
        }
    )
    return bool(
        db.scalar(
            incoming.on_conflict_do_update(
                index_elements=["nonce_hash"],
                set_={"expires_at": incoming.excluded.expires_at},
                where=(
                    CommonPartnerRequestNonces.expires_at <= sa.func.clock_timestamp()
                ),
            ).returning(sa.true()),
        )
    )
