from fastapi import Request, Response
from fastapi.routing import APIRoute


def bounded_route(limit: int) -> type[APIRoute]:
    """Limit streamed request bytes before FastAPI parses JSON."""

    class LimitedRoute(APIRoute):
        def get_route_handler(self):
            endpoint = super().get_route_handler()

            async def checked(request: Request):
                body = bytearray()
                async for chunk in request.stream():
                    if len(body) + len(chunk) > limit:
                        return Response(
                            status_code=413, headers={"Cache-Control": "no-store"}
                        )
                    body.extend(chunk)

                async def receive():
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }

                return await endpoint(Request(request.scope, receive))

            return checked

    return LimitedRoute
