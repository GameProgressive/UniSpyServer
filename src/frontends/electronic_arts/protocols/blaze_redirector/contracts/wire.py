from frontends.electronic_arts.protocols.blaze_redirector.contracts.fire import (
    FireFrame,
)
from core.contracts.electronic_arts.packets import Redirect
from core.contracts.gateway import Response


def exchange(name, request, call):
    clean = request.model_copy(update={"query": "", "body": b""})
    if request.method in ("OPEN", "CLOSE"):
        return Response()
    if request.method != "TCP":
        return Response(status=405, close=True)
    try:
        frame = FireFrame.parse(request.body)
    except ValueError:
        return Response(status=400, close=True)
    if (frame.message_type, frame.component, frame.command) != (0, 5, 1):
        return Response()
    reply = call(clean, Redirect())
    if reply.status != 200:
        return reply
    packet = frame.model_copy(
        update={"message_type": 1, "error": 0, "payload": reply.body}
    )
    return Response(body=packet.build())
