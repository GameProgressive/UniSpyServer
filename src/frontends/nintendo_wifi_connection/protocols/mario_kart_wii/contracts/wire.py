import base64
import json
import re
from email.utils import parsedate_to_datetime

from core.contracts.nintendo_wifi_connection.http import Response
from frontends.nintendo_wifi_connection.library.mii import validate_tracks

from .mail import build_mail

SOAP_PATH = "/RaceService/NintendoRacingService.asmx"
DOWNLOAD = re.compile(
    r"(maindl|messagedl)_([A-Za-z0-9-]{1,16})_([A-Za-z0-9-]{1,16})\.ashx"
)


def exchange(name, request, path, post):
    if request.path in (
        SOAP_PATH,
        "/RaceService/test.txt",
    ) and request.method in ("GET", "HEAD"):
        return Response(
            body=b"GameSpy Race endpoint",
            headers={"content-type": "text/plain; charset=utf-8"},
        )
    resource = request.path.removeprefix("/internal/mkw-race/")
    if resource == "download-artifacts" and request.method in ("POST", "DELETE"):
        try:
            if not DOWNLOAD.fullmatch(json.loads(request.body)["file_name"]):
                return Response(status=400)
        except (TypeError, ValueError, KeyError, RecursionError):
            return Response(status=400)
    if (
        request.method == "POST"
        and request.path.startswith("/internal/mkw-race/")
        and resource
        in {"track-rankings", "special-ghosts", "competitions", "download-artifacts"}
        and len(request.body) <= 12 * 1024**2
    ):
        try:
            data = json.loads(request.body)
            if resource == "track-rankings":
                payload = base64.b64decode(
                    data["payload_base64"].strip(), validate=True
                )
                if len(payload) > 0x39C0:
                    raise ValueError
                if payload:
                    validate_tracks(payload)
            elif resource == "special-ghosts":
                raw = data.pop("entries_base64")
                if not isinstance(raw, list) or len(raw) > 10:
                    raise ValueError
                entries = [base64.b64decode(v.strip(), validate=True) for v in raw]
                if any(len(e) != 132 for e in entries):
                    raise ValueError
                blob = (
                    len(entries).to_bytes(4, "big")
                    + b"".join(e[:4] for e in entries)
                    + b"".join(e[4:] for e in entries)
                    if entries
                    else b""
                )
                data["payload_base64"] = base64.b64encode(blob).decode()
            elif resource == "competitions":
                from .formats import competition_limit

                data["competition_limit"] = competition_limit(
                    base64.b64decode(data["rkc_payload_base64"].strip(), validate=True)
                )
            elif data["file_name"].startswith("messagedl"):
                from .download import message_type

                mime = message_type(
                    base64.b64decode(data["payload_base64"].strip(), validate=True)
                )
                if data.get("content_type", mime).lower() != mime.lower():
                    raise ValueError
                data["content_type"] = mime
            request = request.model_copy(
                update={"body": json.dumps(data, separators=(",", ":")).encode()}
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            RecursionError,
            OverflowError,
        ):
            return Response(status=400)
    envelope = request.model_dump(mode="json")
    if request.path.startswith("/raceservice/"):
        if request.method not in ("GET", "HEAD"):
            return Response(status=405)
        filename = request.path.removeprefix("/raceservice/")
        match = DOWNLOAD.fullmatch(filename)
        if not match:
            return Response(status=404)
        envelope["download"] = [filename, *match.groups()]
        reply = post(path, envelope)
        modified = reply.headers.get("last-modified")
        since = request.headers.get("if-modified-since")
        if modified and since:
            try:
                if (
                    parsedate_to_datetime(since).timestamp()
                    >= parsedate_to_datetime(modified).timestamp()
                ):
                    return Response(status=304, headers={"last-modified": modified})
            except (ValueError, OverflowError, OSError, TypeError):
                pass
        return reply
    if not request.path.startswith("/internal/mkw-race/"):
        if request.path != SOAP_PATH:
            return Response(status=404)
        if request.method != "POST":
            return Response(status=405)
        if len(request.body) > 2 * 1024**2:
            return Response(status=413)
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
