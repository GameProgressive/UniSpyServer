"""Private, service-authenticated profile ownership. Only allowlisted fields leave here."""

import hashlib
import hmac

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

import core.contracts.public_api.service_requests as fnt
from backends.library.database.gamespy import Profiles, SubProfiles, Users
from backends.library.database.protocols.public_api import (
    PublicApiGames,
    PublicApiProfileClaims,
)
from core.settings import runtime_options


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sub: str = Field(min_length=1, max_length=255)
    uniquenick: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024, repr=False)


def _create(db: Session, claim: Claim):
    candidates = db.execute(
        sa.select(SubProfiles.id, SubProfiles.profile_id, Users.password)
        .select_from(
            sa.join(
                sa.join(SubProfiles, Profiles, (Profiles.id == SubProfiles.profile_id)),
                Users,
                (Users.id == Profiles.user_id),
            )
        )
        .where(
            sa.and_(
                (
                    sa.func.lower(SubProfiles.unique_nick)
                    == sa.func.lower(sa.bindparam("nick"))
                ),
                sa.not_(sa.or_(Users.banned, Users.deleted)),
            )
        )
        .order_by(SubProfiles.profile_id, SubProfiles.namespace_id, SubProfiles.id)
        .with_for_update(read=True, of=[SubProfiles, Profiles, Users]),
        {"nick": claim.uniquenick},
    ).all()
    if not candidates:
        return 404, {"error": "no such profile"}
    # GameSpy stores the legacy GP challenge verifier, never accept it as a password.
    digest = (
        hashlib.md5(claim.password.encode(), usedforsecurity=False).hexdigest().encode()
    )
    found = next(
        (
            r
            for r in candidates
            if hmac.compare_digest(r.password.lower().encode(), digest)
        ),
        None,
    )
    if found is None:
        return 401, {"error": "incorrect password"}
    params = {"sub": claim.sub, "profile": found.profile_id, "id": found.id}
    inserted = db.scalar(
        pg.insert(PublicApiProfileClaims)
        .values(
            {
                "subject": claim.sub,
                "profile_id": found.profile_id,
                "subprofile_id": found.id,
            }
        )
        .on_conflict_do_nothing(index_elements=["profile_id"])
        .returning(PublicApiProfileClaims.id)
        .execution_options(dml_strategy="orm"),
    )
    row = (
        db.execute(
            sa.select(
                PublicApiProfileClaims.id,
                sa.func.coalesce(PublicApiGames.game_id, sa.literal(0)).label("gameId"),
                PublicApiProfileClaims.profile_id.label("profileId"),
                SubProfiles.unique_nick.label("uniquenick"),
                Profiles.nick,
                sa.cast(SubProfiles.namespace_id, sa.Text).label("namespace"),
                PublicApiProfileClaims.claimed_at.label("claimedAt"),
            )
            .select_from(
                sa.join(
                    sa.join(
                        sa.join(
                            PublicApiProfileClaims,
                            Profiles,
                            (Profiles.id == PublicApiProfileClaims.profile_id),
                        ),
                        SubProfiles,
                        sa.and_(
                            (SubProfiles.id == PublicApiProfileClaims.subprofile_id),
                            (SubProfiles.profile_id == Profiles.id),
                        ),
                    ),
                    PublicApiGames,
                    (PublicApiGames.slug == sa.func.lower(SubProfiles.game_name)),
                    isouter=True,
                )
            )
            .where(
                sa.and_(
                    (PublicApiProfileClaims.subject == sa.bindparam("sub")),
                    (PublicApiProfileClaims.profile_id == sa.bindparam("profile")),
                )
            ),
            params,
        )
        .mappings()
        .first()
    )
    if not row:
        return 409, {"error": "profile already claimed"}
    return (201 if inserted else 200), {"claim": dict(row)}


def handle(
    db: Session, request: fnt.CatalogRequest, query: dict[str, str], key: str | None
):
    token = runtime_options.get("UNISPY_PUBLIC_API_SERVICE_TOKEN", "")
    if len(token) < 32:
        return 503, {"error": "claims_disabled"}
    if not hmac.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + token).encode()
    ):
        return 401, {"error": "unauthorized"}
    if request.method == "POST" and key is None:
        return _create(db, Claim.model_validate(request.command.claim))
    sub = query.get("sub", "")
    if not 1 <= len(sub) <= 255:
        return 400, {"error": "missing_sub"}
    if request.method == "GET" and key is None:
        rows = db.execute(
            sa.select(
                PublicApiProfileClaims.id,
                sa.func.coalesce(PublicApiGames.game_id, sa.literal(0)).label("gameId"),
                PublicApiProfileClaims.profile_id.label("profileId"),
                SubProfiles.unique_nick.label("uniquenick"),
                Profiles.nick,
                sa.cast(SubProfiles.namespace_id, sa.Text).label("namespace"),
                PublicApiProfileClaims.claimed_at.label("claimedAt"),
            )
            .select_from(
                sa.join(
                    sa.join(
                        sa.join(
                            PublicApiProfileClaims,
                            Profiles,
                            (Profiles.id == PublicApiProfileClaims.profile_id),
                        ),
                        SubProfiles,
                        sa.and_(
                            (SubProfiles.id == PublicApiProfileClaims.subprofile_id),
                            (SubProfiles.profile_id == Profiles.id),
                        ),
                    ),
                    PublicApiGames,
                    (PublicApiGames.slug == sa.func.lower(SubProfiles.game_name)),
                    isouter=True,
                )
            )
            .where(PublicApiProfileClaims.subject == sa.bindparam("sub"))
            .order_by(
                PublicApiProfileClaims.claimed_at.desc(),
                PublicApiProfileClaims.id.desc(),
            ),
            {"sub": sub},
        ).mappings()
        return 200, {"claims": [dict(r) for r in rows]}
    if request.method == "DELETE" and key is not None:
        if int(key) > 2**63 - 1:
            raise ValueError
        deleted = db.scalar(
            sa.delete(PublicApiProfileClaims)
            .where(
                sa.and_(
                    (PublicApiProfileClaims.id == sa.bindparam("id")),
                    (PublicApiProfileClaims.subject == sa.bindparam("sub")),
                )
            )
            .returning(PublicApiProfileClaims.id)
            .execution_options(synchronize_session=False),
            {"id": int(key), "sub": sub},
        )
        return (204, None) if deleted else (404, {"error": "not_found"})
    return 405, {"error": "method_not_allowed"}
