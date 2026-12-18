"""Authenticate frontend transport before dispatching HTTP and WebSocket requests."""

import asyncio
import time
from contextvars import ContextVar
from threading import Lock
from uuid import UUID, uuid5

import httpx
import jwt
from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, QueryParams
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from core.configs import CONFIG

from .register import _online

_subject: ContextVar[str | None] = ContextVar("frontend_subject", default=None)
HEALTH = {"/health", "/health/live", "/health/ready"}
REGISTRATION = {
    "/",
    "/services/register",
    "/services/heartbeat",
    "/services/unregister",
}


def subject():
    return _subject.get()


class Keys:
    def __init__(self):
        self.lock = Lock()
        self.keys = {}
        self.next_refresh = 0
        self.expires = 0

    def get(self, kid, config):
        with self.lock:
            now = time.monotonic()
            if now >= self.next_refresh and (
                now >= self.expires or kid not in self.keys
            ):
                self.next_refresh = now + 15
                response = httpx.get(
                    config.origin.rstrip("/") + "/.well-known/jwks.json",
                    timeout=config.timeout,
                    trust_env=False,
                    follow_redirects=False,
                )
                response.raise_for_status()
                self.keys = {
                    item["kid"]: jwt.PyJWK(item).key
                    for item in response.json()["keys"]
                    if item.get("kty") == "RSA"
                    and item.get("alg") == "RS256"
                    and item.get("use") == "sig"
                }
                self.expires = now + 300
            if now >= self.expires:
                raise ValueError("Expired signing keys")
            return self.keys[kid]


def verify(headers, keys, config):
    values = headers.getlist("x-unispy-frontend") or headers.getlist("authorization")
    if len(values) != 1 or not values[0].startswith("Bearer "):
        raise ValueError("Missing bearer")
    token = values[0][7:]
    header = jwt.get_unverified_header(token)
    if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
        raise ValueError("Invalid JWT header")
    claims = jwt.decode(
        token,
        keys.get(header["kid"], config),
        algorithms=["RS256"],
        issuer=config.origin.rstrip("/"),
        audience="unispy-backend",
        options={
            "strict_aud": True,
            "require": [
                "exp",
                "iat",
                "sid",
                "sub",
                "jti",
                "instance_id",
                "frontend_id",
                "scope",
            ],
        },
    )
    if (
        claims["scope"] != "frontend:register frontend:access"
        or not all(type(claims[k]) is int for k in ("iat", "exp"))
        or not 0 < claims["exp"] - claims["iat"] <= 900
    ):
        raise ValueError("Invalid frontend grant")
    for field in ("frontend_id", "instance_id", "sub", "sid", "jti"):
        if not UUID(claims[field]).int:
            raise ValueError("Invalid UUID")
    return claims


def owner(claims):
    # Scope the existing lease UUID to the authenticated session across token rotations.
    return uuid5(
        UUID(claims["instance_id"]),
        claims["sub"] + ":" + claims["sid"] + ":" + claims["frontend_id"],
    )


def lease_instance(request: Request, instance: UUID | None):
    claims = request.scope.get("frontend")
    if claims is None:
        return instance
    if instance != UUID(claims["instance_id"]):
        raise HTTPException(403, "Frontend instance mismatch")
    return owner(claims)


def owns(claims, server_id):
    with Session(get_engine()) as db:
        return (
            db.scalar(
                select(FrontendInfo.id).where(
                    FrontendInfo.server_id == server_id,
                    FrontendInfo.instance_id == owner(claims),
                    _online(),
                )
            )
            is not None
        )


async def require_listener(request: HTTPConnection):
    if (
        not isinstance(request, Request)
        or "frontend" not in request.scope
        or request.url.path in REGISTRATION
    ):
        return
    try:
        sid = UUID((await request.json())["info"]["server_id"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(400, "Missing server ID") from None
    if not await run_in_threadpool(owns, request.scope["frontend"], sid):
        raise HTTPException(403, "Inactive frontend lease")


class FrontendAuth:
    def __init__(self, app):
        self.app = app
        self.keys = Keys()

    async def __call__(self, scope, receive, send):
        ws = scope["type"] == "websocket"
        server_id = None
        if (
            scope["type"] not in ("http", "websocket")
            or not CONFIG.private
            or CONFIG.backend.authentication.mode == "local"
            or (not ws and scope["path"] in HEALTH)
        ):
            return await self.app(scope, receive, send)
        try:
            if scope["scheme"] != ("wss" if ws else "https"):
                raise ValueError("TLS required")
            claims = await run_in_threadpool(
                verify, Headers(scope=scope), self.keys, CONFIG.backend.authentication
            )
            if ws:
                ids = QueryParams(scope["query_string"]).getlist("server_id")
                if len(ids) != 1:
                    raise ValueError("Missing server ID")
                server_id = UUID(ids[0])
                if not await run_in_threadpool(owns, claims, server_id):
                    raise ValueError("Bad lease")
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            jwt.PyJWTError,
            httpx.HTTPError,
        ):
            if ws:
                return await send({"type": "websocket.close", "code": 1008})
            return await JSONResponse(
                {"detail": "Frontend authentication required"}, status_code=401
            )(scope, receive, send)
        scope["frontend"] = claims
        context = _subject.set(claims["sub"])
        try:
            if not ws:
                return await self.app(scope, receive, send)
            assert server_id is not None
            subscription = asyncio.create_task(self.app(scope, receive, send))
            try:
                async with asyncio.timeout(max(0, claims["exp"] - time.time())):
                    while not subscription.done():
                        done, _ = await asyncio.wait({subscription}, timeout=30)
                        if not done and not await run_in_threadpool(
                            owns, claims, server_id
                        ):
                            break
                    if subscription.done():
                        return await subscription
            except TimeoutError:
                pass
            finally:
                if not subscription.done():
                    subscription.cancel()
                    await asyncio.gather(subscription, return_exceptions=True)
            await send({"type": "websocket.close", "code": 1008})
        finally:
            _subject.reset(context)
