import hashlib
import json
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand


def exchange(name, request, path, post):
    data = WebCommand()
    body = request.body
    try:
        if request.path == "/internal/dls1/policies" and request.method == "POST":
            policy = json.loads(body)
            if isinstance(policy, dict):
                password = policy.pop("password", None)
                policy.pop("password_hash", None)
                if password is not None:
                    if not isinstance(password, str):
                        raise ValueError
                    policy["password_hash"] = hashlib.sha256(
                        password.strip().encode()
                    ).hexdigest()
                body = json.dumps(policy).encode()
        if request.path == "/download":
            body = b""
            data.pairs = parse_qsl(
                request.body.decode(),
                keep_blank_values=True,
                errors="strict",
                max_num_fields=64,
            )

            data.pairs = [
                (
                    k,
                    hashlib.sha256(v.strip().encode()).hexdigest()
                    if k == "passwd" and v.strip()
                    else v,
                )
                for k, v in data.pairs
            ]
    except (ValueError, ET.ParseError, RecursionError):
        if request.path == "/internal/dls1/policies":
            body = b""
        data.pairs = None
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path,
        clean.model_dump(mode="json")
        | data.model_dump(mode="json", exclude={"headers"}),
    )
