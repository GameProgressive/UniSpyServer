from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand
from frontends.library.transport.xml import operation


def exchange(name, request, call):
    data = WebCommand()
    try:
        body = request.body
        if not request.path.startswith("/internal/"):
            body = b""
            if request.method == "POST":
                data.nodes = operation(request.body, strict=True)
    except (ValueError, ET.ParseError):
        data.pairs = None
    return call(request.model_copy(update={"query": "", "body": body}), data)
