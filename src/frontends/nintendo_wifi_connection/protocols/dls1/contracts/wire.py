from core.contracts.nintendo_wifi_connection.http import Response
import json
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand
from frontends.library.passwords import enroll


def exchange(name, request, path, post):
    if request.path == "/" and request.method in ("GET", "HEAD"):
        return Response(
            body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
        )
    if request.path == "/download" and request.method != "POST":
        return Response(status=405)
    data = WebCommand()
    body = request.body
    try:
        if request.path == "/internal/dls1/policies" and request.method == "POST":
            policy = json.loads(body)
            if isinstance(policy, dict):
                password = policy.pop("password", None)
                policy.pop("password_hash", None)
                policy.pop("account_grant", None)
                policy.pop("grant_envelope", None)
                if password is not None:
                    if not isinstance(password, str):
                        raise ValueError
                    policy["account_grant"], policy["grant_envelope"] = enroll(
                        "dls1", password.strip().encode()
                    )
                body = json.dumps(policy).encode()
        if request.path == "/download":
            body = b""
            data.pairs = parse_qsl(
                request.body.decode(),
                keep_blank_values=True,
                errors="strict",
                max_num_fields=64,
            )

    except (ValueError, ET.ParseError, RecursionError):
        if request.path == "/internal/dls1/policies":
            body = b""
        data.pairs = None
    if request.path == "/download" and request.method == "POST":
        import re

        if len(request.body) > 2 * 1024**2:
            return Response(status=413)
        fields = {k: v.strip() for k, v in data.pairs or []}
        if data.pairs is None or not fields.get("action") or not fields.get("gamecd"):
            return Response(
                status=400,
                body=b"invalid form body"
                if data.pairs is None
                else b"missing action or gamecd",
                headers={"Content-Type": "text/plain; charset=utf-8"},
            )
        if not re.fullmatch("[A-Za-z0-9]{4}", fields["gamecd"]) or any(
            "\x00" in v for v in fields.values()
        ):
            return Response(status=400)
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path,
        clean.model_dump(mode="json")
        | data.model_dump(mode="json", exclude={"headers"}),
    )
