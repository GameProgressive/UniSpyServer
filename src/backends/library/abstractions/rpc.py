"""Transport safeguards for private frontend calls, before FastAPI decodes JSON."""

from collections.abc import Callable
from hmac import compare_digest

from fastapi import HTTPException, Request
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import Response


def protected_route(
    token_provider: Callable[[], str], body_limit: int
) -> type[APIRoute]:
    cap = (body_limit + 2) // 3 * 4 + 256 * 1024

    class FrontendRoute(APIRoute):
        def get_route_handler(self):
            endpoint = super().get_route_handler()

            async def checked(request: Request) -> Response:
                try:
                    secret = token_provider()
                except ValueError as exc:
                    raise HTTPException(404, "Service disabled") from exc
                values = request.headers.getlist("authorization")
                if len(values) != 1 or not compare_digest(
                    values[0].encode(), ("Bearer " + secret).encode()
                ):
                    raise HTTPException(403, "Untrusted frontend")
                body = bytearray()
                async for part in request.stream():
                    if len(body) + len(part) > cap:
                        raise HTTPException(413, "Message too large")
                    body.extend(part)

                # The stream has been consumed. Supply the validated buffer once.
                async def receive():
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }

                request.scope["headers"] = [
                    (k, v) for k, v in request.scope["headers"] if k != b"content-type"
                ] + [(b"content-type", b"application/json")]
                try:
                    return await endpoint(Request(request.scope, receive))
                except SQLAlchemyError as exc:
                    raise HTTPException(503, "Protocol storage unavailable") from exc

            return checked

    return FrontendRoute
