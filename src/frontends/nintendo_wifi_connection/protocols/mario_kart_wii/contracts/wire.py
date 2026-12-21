import base64
import json
from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library.mii import validate_tracks

from .mail import build_mail


def exchange(name, request, path, post):
    if (
        request.method == "POST"
        and request.path == "/internal/mkw-race/track-rankings"
        and len(request.body) <= 12 * 1024**2
    ):
        try:
            payload = base64.b64decode(
                json.loads(request.body)["payload_base64"].strip(), validate=True
            )
            if payload:
                validate_tracks(payload)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return Response(status=400)
    envelope = request.model_dump(mode="json")
    if (
        request.path != "/internal/mkw-race/wc24-mail"
        or request.method != "POST"
        or len(request.body) > 12 * 1024**2
    ):
        return post(path, envelope)
    # Ask for operator authorization before rendering the title-specific mail.
    envelope["body"] = "e30="
    reply = post(path, envelope)
    if reply.status != 200:
        return reply
    try:
        reply.body = json.dumps(build_mail(json.loads(request.body))).encode()
    except (
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
        RecursionError,
        OverflowError,
    ):
        return reply.model_copy(update={"status": 400, "headers": {}})
    return reply
