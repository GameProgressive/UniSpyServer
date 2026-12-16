from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.gateway import Response
from core.contracts.web_command import WebCommand


def exchange(name, request, call):
    data = WebCommand()
    try:
        body = request.body
        if len(body) > 16384:
            return Response(status=413)
        body = b""
        raw = (
            request.query
            if request.path == "/support/reqemail.asp"
            else request.body.decode()
        )
        data.pairs = parse_qsl(raw, max_num_fields=100, errors="strict")
    except (ValueError, ET.ParseError):
        data.pairs = None
    return call(request.model_copy(update={"query": "", "body": body}), data)
