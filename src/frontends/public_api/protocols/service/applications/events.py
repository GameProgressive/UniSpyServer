"""Binary HTTP, legacy line delimiters and bounded chunked uploads."""

import select
from threading import BoundedSemaphore

from core.contracts.gateway import Request, Response
from frontends.library.network.http_handler import HttpHandler

_event_slots = BoundedSemaphore(32)


def stream(client, handler: HttpHandler, request: Request) -> Response | None:
    # Never keep a database transaction open while waiting for an update.
    if not _event_slots.acquire(blocking=False):
        return Response(status=503)
    try:
        for index in range(12):
            reply = client.exchange(request)
            if reply.status != 200 or "ETag" not in reply.headers:
                return reply if index == 0 else None
            if index == 0:
                handler.close_connection = True
                handler.send_response_only(200)
                for name, value in reply.headers.items():
                    handler.send_header(name, value)
                handler.send_header("Connection", "close")
                handler.end_headers()
            handler.conn._client.log_network_sending(reply.body)
            handler.wfile.write(reply.body)
            handler.wfile.flush()
            request.headers["last-event-id"] = reply.headers["ETag"].strip('"')
            if select.select([handler.connection], [], [], 5)[0]:
                break
    except (OSError, ValueError):
        pass
    finally:
        _event_slots.release()
    return None


from frontends.library.network.http_listener import Client


class EventClient(Client):
    def dispatch(self, handler: HttpHandler, request: Request) -> Response | None:
        if request.path == "/v1/events" and request.method == "GET":
            return stream(self, handler, request)
        return super().dispatch(handler, request)
