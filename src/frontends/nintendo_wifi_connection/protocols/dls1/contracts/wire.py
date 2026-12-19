from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand


def exchange(name, request, path, post):
    data = WebCommand()
    body = request.body
    try:
        if request.path == "/download":
            body = b""
            data.pairs = parse_qsl(
                request.body.decode(),
                keep_blank_values=True,
                errors="strict",
                max_num_fields=64,
            )

    except (ValueError, ET.ParseError):
        data.pairs = None
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path,
        clean.model_dump(mode="json")
        | data.model_dump(mode="json", exclude={"headers"}),
    )
