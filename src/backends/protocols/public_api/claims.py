"""Private, service-authenticated profile ownership. Only allowlisted fields leave here."""

from core.settings import runtime_options
import hashlib
import hmac

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

import core.contracts.public_api.service_requests as fnt


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sub: str = Field(min_length=1, max_length=255)
    uniquenick: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024, repr=False)


_READ = """
SELECT c.id, coalesce(g.game_id,0) AS "gameId", c.profile_id AS "profileId",
       s.unique_nick AS uniquenick,p.nick,s.namespace_id::text AS namespace,c.claimed_at AS "claimedAt"
FROM public_api.profile_claims c
JOIN gamespy.profiles p ON p.id=c.profile_id
JOIN gamespy.subprofiles s ON s.id=c.subprofile_id AND s.profile_id=p.id
LEFT JOIN public_api.games g ON g.slug=lower(s.game_name)
WHERE c.subject=:sub
"""


def _create(db: Session, claim: Claim):
    candidates = db.execute(
        text("""
        SELECT s.id,s.profile_id,u.password FROM gamespy.subprofiles s
        JOIN gamespy.profiles p ON p.id=s.profile_id
        JOIN gamespy.users u ON u.id=p.user_id
        WHERE lower(s.unique_nick)=lower(:nick) AND NOT (u.banned OR u.deleted)
        ORDER BY s.profile_id,s.namespace_id,s.id
        FOR SHARE OF s,p,u
    """),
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
        text("""INSERT INTO public_api.profile_claims(subject,profile_id,subprofile_id)
        VALUES (:sub,:profile,:id) ON CONFLICT(profile_id) DO NOTHING RETURNING id"""),
        params,
    )
    row = (
        db.execute(text(_READ + " AND c.profile_id=:profile"), params)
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
            text(_READ + " ORDER BY c.claimed_at DESC,c.id DESC"), {"sub": sub}
        ).mappings()
        return 200, {"claims": [dict(r) for r in rows]}
    if request.method == "DELETE" and key is not None:
        if int(key) > 2**63 - 1:
            raise ValueError
        deleted = db.scalar(
            text(
                "DELETE FROM public_api.profile_claims WHERE id=:id AND subject=:sub RETURNING id"
            ),
            {"id": int(key), "sub": sub},
        )
        return (204, None) if deleted else (404, {"error": "not_found"})
    return 405, {"error": "method_not_allowed"}
