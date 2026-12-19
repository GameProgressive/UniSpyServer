from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand


def exchange(name, request, path, post):
    data = WebCommand()
    body = request.body
    try:
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="replace", max_num_fields=32
        )
        if dict(data.pairs).get("p") == "account.createdata":
            value = body.strip(bytes(1)).strip()
            if value.isdigit() and len(value) <= 10:
                data.pid = int(value)

    except (ValueError, ET.ParseError):
        data.pairs = None
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path,
        clean.model_dump(mode="json")
        | data.model_dump(mode="json", exclude={"headers"}),
    )
