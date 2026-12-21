"""Authenticate frontend transport before dispatching HTTP and WebSocket requests."""

import asyncio
import secrets
from . import launch
import json
from . import deployment, local_identity, client_sessions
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
from starlette.datastructures import QueryParams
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


def verify(token, keys, config):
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
        claims["scope"]
        != (
            "frontend:service"
            if claims.get("deployment") == "shared"
            else "frontend:register frontend:access"
        )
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


async def dispatch(app, scope, receive, send, state):
    """Attach credentials only after successful handler completion."""
    start = None
    success = False

    async def outgoing(event):
        nonlocal start, success
        if event["type"] == "http.response.start":
            success = event["status"] == 200
            if success and state.get("response"):
                start = event
                return
        if start:
            body = json.loads(event["body"])
            body["info"] = state["response"]
            event["body"] = json.dumps(body, separators=(",", ":")).encode()
            start["headers"] = [
                (k, v) for k, v in start["headers"] if k.lower() != b"content-length"
            ]
            start["headers"].append(
                (b"content-length", str(len(event["body"])).encode())
            )
            await send(start)
            start = None
        await send(event)

    try:
        await app(scope, receive, outgoing)
    finally:
        remote = state.get("remote")
        close = state.get("close")
        if remote and (not success or not state.get("response")):
            close = [remote["binding_id"]]
        if close and isinstance(
            deployment.provider, deployment.UniSpyNetAuthentication
        ):
            try:
                await run_in_threadpool(deployment.provider.sessions, close, True)
            except httpx.HTTPError:
                pass  # Platform expiry bounds a failed logout.


class FrontendAuth:
    def __init__(self, app):
        self.app = app
        self.keys = Keys()

    async def __call__(self, scope, receive, send):
        nonce = None
        ws = scope["type"] == "websocket"
        server_id = None
        if (
            scope["type"] not in ("http", "websocket")
            or not CONFIG.private
            or (not ws and scope["path"] in HEALTH | {"/identity/local"})
        ):
            return await self.app(scope, receive, send)
        original_receive, original_send = receive, send
        config = CONFIG.backend.authentication
        online = config.mode == "unispynet"
        try:
            if online and scope["scheme"] != ("wss" if ws else "https"):
                raise ValueError("TLS required")
            if ws:
                opening = await receive()
                if opening["type"] != "websocket.connect":
                    return
                await send({"type": "websocket.accept"})
                if online:
                    nonce = secrets.token_urlsafe(32)
                    await send(
                        {"type": "websocket.send", "text": json.dumps({"nonce": nonce})}
                    )
                frame = await asyncio.wait_for(receive(), timeout=5)
                raw = frame["text"]
                if len(raw) > 16384:
                    raise ValueError("Oversized authentication")
                packet = json.loads(raw)
                scope["event_ack"] = packet.get("event_ack") is True
                first = True

                async def replay():
                    nonlocal first
                    if first:
                        first = False
                        return opening
                    return await original_receive()

                async def forward(event):
                    if event["type"] != "websocket.accept":
                        await original_send(event)

                receive, send = replay, forward
            else:
                raw = bytearray()
                while True:
                    event = await receive()
                    if event["type"] == "http.disconnect":
                        return
                    raw.extend(event.get("body", b""))
                    if len(raw) > 32 * 1024 * 1024:
                        return await JSONResponse({"detail": "Request too large"}, 413)(
                            scope, receive, send
                        )
                    if not event.get("more_body"):
                        break
                packet = json.loads(raw)
                pending = True

                async def replay_body():
                    nonlocal pending
                    if pending:
                        pending = False
                        return {
                            "type": "http.request",
                            "body": bytes(raw),
                            "more_body": False,
                        }
                    return await original_receive()

                receive = replay_body
            info = packet["info"]
            claims: dict
            if online:
                claims = await run_in_threadpool(
                    verify, info["frontend_token"], self.keys, config
                )
                if not claims.get("cnf", {}).get("jkt") or any(
                    claims[k] != info[k] for k in ("frontend_id", "instance_id")
                ):
                    raise ValueError("Grant mismatch")
                result = await run_in_threadpool(
                    launch.authorize,
                    claims,
                    info,
                    scope["path"],
                    "GET" if ws else scope["method"],
                    nonce,
                )
                if result is not None:
                    return await JSONResponse(result)(scope, receive, send)
            else:
                claims = await run_in_threadpool(local_identity.validate, info)
            if not UUID(info["connection_id"]).int:
                raise ValueError("Invalid connection")
            server_id = UUID(info["server_id"])
            if ws:
                if QueryParams(scope["query_string"]).getlist("server_id") != [
                    str(server_id)
                ] or not await run_in_threadpool(owns, claims, server_id):
                    raise ValueError("Bad listener")
            data = packet.get("data") or {}
            hosted = claims.get("deployment") == "shared"
            if hosted and not online and not config.allow_shared_local:
                raise ValueError("Hosted LAN disabled")
            transport = owner(claims)
            state = dict(
                hosted=hosted,
                transport=transport,
                info=info,
                owner=uuid5(
                    transport,
                    str(UUID(info["connection_id"]))
                    + ":"
                    + str(info.get("login_request_id", "")),
                )
                if hosted
                else transport,
                subject=str(claims["sub"]) if online and not hosted else None,
                control=scope["path"] in REGISTRATION
                or scope["path"] == "/identity/sign-out",
                game=str(data.get("game_name") or "")[:160],
                service=scope["path"].rsplit("/", 1)[0][:160],
            )
            if not ws:
                if scope["path"] not in REGISTRATION and not await run_in_threadpool(
                    owns, claims, server_id
                ):
                    return await JSONResponse(
                        {"detail": "Inactive frontend lease"}, 403
                    )(scope, receive, send)
                if (
                    hosted
                    and scope["path"] in REGISTRATION
                    and any(
                        info.get(k)
                        for k in (
                            "client_session_id",
                            "client_session_token",
                            "continuation",
                        )
                    )
                ):
                    raise ValueError("Unexpected player credentials on service request")
                try:
                    await run_in_threadpool(client_sessions.validate, state)
                except HTTPException as exc:
                    if hosted and info.get("client_session_id"):
                        raise HTTPException(401, "Player binding expired") from exc
                    raise
        except HTTPException as exc:
            return await JSONResponse({"detail": exc.detail}, exc.status_code)(
                scope, receive, send
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            TimeoutError,
            jwt.PyJWTError,
            httpx.HTTPError,
        ):
            if ws:
                return await original_send({"type": "websocket.close", "code": 1008})
            return await JSONResponse(
                {"detail": "Frontend authentication required"}, 401
            )(scope, receive, send)
        scope["frontend"] = claims
        context = _subject.set(state["subject"])
        session_context = client_sessions.current.set(state)
        try:
            if not ws:
                return await dispatch(self.app, scope, receive, send, state)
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
                        if not done and online:
                            await run_in_threadpool(launch.status, claims, info)
                        if not done and not online:
                            try:
                                await run_in_threadpool(local_identity.validate, info)
                            except ValueError:
                                break
                    if subscription.done():
                        return await subscription
            except (TimeoutError, httpx.HTTPError, ValueError):
                pass
            finally:
                if not subscription.done():
                    subscription.cancel()
                    await asyncio.gather(subscription, return_exceptions=True)
            await send({"type": "websocket.close", "code": 1008})
        finally:
            client_sessions.current.reset(session_context)
            _subject.reset(context)
