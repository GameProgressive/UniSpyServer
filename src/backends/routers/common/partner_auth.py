"""Authenticated partner resolver. This endpoint never issues credentials."""

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backends.library.abstractions.bounded import bounded_route
from backends.library.database.engine import get_engine
from backends.services.partner_auth import service, wire
from backends.services.partner_auth.data import claim_nonce
from backends.services.partner_auth.requests import ResolveRequest
from core.settings import runtime_options

router = APIRouter(route_class=bounded_route(wire.MAX_RESOLVER_BODY_BYTES))
_NO_STORE = {"Cache-Control": "no-store"}


def _resolve(issuer: str, request: Request, body: bytes) -> Response:
    try:
        with Session(get_engine()) as db:
            # Commit the nonce before resolution so a failed lookup cannot allow replay.
            with db.begin():
                keys = service.public_keys(db, issuer, "request")
                query = wire.verify_request(
                    request.headers,
                    body,
                    keys,
                    lambda key, ttl: claim_nonce(key, ttl, db),
                )
            # Only the designated authority's own grants may be exported.
            identity = service.local_grant(db, query, issuer)
            if identity is None:
                return Response(status_code=404, headers=_NO_STORE)
            payload, headers = wire.sign_response(
                identity, wire.SigningKey.from_config("RESPONSE")
            )
            return Response(payload, headers={**headers, **_NO_STORE})
    except wire.WireError as exc:
        return Response(status_code=exc.status_code, headers=_NO_STORE)
    except (SQLAlchemyError, ValueError):
        return Response(status_code=503, headers=_NO_STORE)


@router.post("/internal/partner-auth/resolve", include_in_schema=False)
async def resolve_partner(request: Request, envelope: ResolveRequest) -> Response:
    issuer = runtime_options.get("UNISPY_PARTNER_AUTH_RESOLVER_ISSUER")
    if not issuer:
        return Response(status_code=404, headers=_NO_STORE)
    # Verify the exact signed bytes, including info. Never reserialize the DTO.
    return await run_in_threadpool(_resolve, issuer, request, await request.body())
