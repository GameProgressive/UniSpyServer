"""Normalize binary operator uploads before submitting them to storage."""

import base64
import json
from urllib.parse import parse_qsl, unquote


def prepare(data):
    path = data.path
    if not path.startswith("/internal/"):
        data.asset_key = unquote(path)
        return
    try:
        if data.method == "GET" and hasattr(data, "filters"):
            data.filters = dict(parse_qsl(data.query, max_num_fields=20))
            data.query = ""
        if data.method == "DELETE":
            data.asset_key = unquote(path.rsplit("/", 1)[-1], errors="strict")
        if data.method != "POST":
            return
        values = json.loads(data.body)
        if not isinstance(values, dict):
            return
        field = {
            "download-artifacts": "payload_base64",
            "track-rankings": "payload_base64",
            "special-ghosts": "payload_base64",
            "competitions": "rkc_payload_base64",
            "content": "body_base64",
            "assets": "body_base64",
            "mail": "body_base64",
            "download-content": "body_base64",
        }.get(path.rsplit("/", 1)[-1])
        if field:
            encoded = values.pop(field)
            if path.startswith(("/internal/mkw-race/", "/internal/wapp/")):
                encoded = encoded.strip()
            data.asset = base64.b64decode(encoded, validate=True)
            data.body = json.dumps(values, ensure_ascii=False).encode()
        if path == "/internal/mkw-race/contests":
            for ghost in values["ghosts"]:
                raw = bytes.fromhex(ghost["raw_data_hex"])
                if not 0 < len(raw) <= 16000:
                    raise ValueError
                ghost["raw_data_hex"] = raw.hex()
            data.body = json.dumps(values, ensure_ascii=False).encode()
    except (TypeError, ValueError, KeyError, RecursionError, AttributeError):
        data.invalid_publication = True
