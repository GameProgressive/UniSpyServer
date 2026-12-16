from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand


def exchange(name, request, call):
    data = WebCommand()
    try:
        body = request.body
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="strict", max_num_fields=64
        )
    except (ValueError, ET.ParseError):
        data.pairs = None
    return call(request.model_copy(update={"query": "", "body": body}), data)
