import hashlib
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand


def exchange(name, request, call):
    data = WebCommand()
    body = request.body
    try:
        import json

        body = b""
        if request.method == "POST" and request.path == "/v1/claims":
            try:
                obj = json.loads(request.body)
                if isinstance(obj, dict):
                    password = obj.pop("password", None)
                    if (
                        isinstance(password, str)
                        and 0 < len(password) <= 1024
                        and "password_hash" not in obj
                    ):
                        obj["password_hash"] = hashlib.md5(
                            password.encode(), usedforsecurity=False
                        ).hexdigest()
                        data.claim = obj
            except (ValueError, RecursionError):
                pass
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="strict", max_num_fields=32
        )
        if len(dict(data.pairs)) != len(data.pairs):
            raise ValueError("Duplicate parameters")
    except (ValueError, ET.ParseError):
        from core.contracts.gateway import Response

        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": "no-store",
        }
        if not request.path.startswith("/v1/claims"):
            headers.update(
                {
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Expose-Headers": "ETag",
                }
            )
        return Response(
            status=400, headers=headers, body=b'{"error":"invalid_request"}'
        )
    return call(request.model_copy(update={"query": "", "body": body}), data)
