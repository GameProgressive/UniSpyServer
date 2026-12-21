import json

from .mail import build_mail


def exchange(name, request, path, post):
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
