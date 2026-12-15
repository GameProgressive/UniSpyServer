from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.gateway import Response
from core.contracts.web_command import WebCommand

SERVICES = {
    "PublicAPI",
    "AccountWeb",
    "PT",
    "BFMC",
    "Crysis2",
    "Direct2Game",
    "Brigades",
}
RACE_PATH = "/RaceService/NintendoRacingService.asmx"


def operation(name: str, body: bytes) -> list[tuple[int, str, str | None]]:
    if len(body) > (512 * 1024 if name == "Brigades" else 2 * 1024**2):
        raise ValueError
    xml = body.decode()
    if (
        "<!DOCTYPE" in xml
        or "<!ENTITY" in xml
        or chr(0) in xml
        or (name == "Direct2Game" and "<!" in xml)
    ):
        raise ValueError
    root = ET.fromstring(xml)
    for index, node in enumerate(root.iter()):
        if index >= 16384:
            raise ValueError
        node.tag = node.tag.rsplit("}", 1)[-1]
    if name != "MKWRace":
        if root.tag == "Envelope":
            bodies = root.findall("Body")
            if len(bodies) != 1 or len(bodies[0]) != 1:
                raise ValueError
            root = bodies[0][0]
        elif name == "Brigades" and root.tag == "Body" and len(root) == 1:
            root = root[0]
    nodes = []
    stack = [(-1, root)]
    while stack:
        parent, node = stack.pop()
        stack.extend((len(nodes), child) for child in reversed(node))
        nodes.append((parent, node.tag, node.text))
    return nodes


def prepare(name: str, request):
    data = WebCommand()
    body = request.body
    try:
        if name in ("Brigades", "Direct2Game", "MKWRace"):
            if not request.path.startswith("/internal/"):
                body = b""
                if request.method == "POST":
                    data.nodes = operation(name, request.body)
                    if name == "MKWRace":
                        import base64

                        from core.contracts.dwc.mii import validate_mii

                        cleaned = []
                        for parent, tag, value in data.nodes:
                            if tag == "playerinfobase64":
                                try:
                                    player = base64.b64decode(
                                        (value or "").strip(), validate=True
                                    )
                                    if len(player) != 80 or player[76] > 3:
                                        raise ValueError
                                    validate_mii(player[:76])
                                    data.players.append(player)
                                except ValueError:
                                    data.players.append(None)
                                value = str(len(data.players) - 1)
                            cleaned.append((parent, tag, value))
                        data.nodes = cleaned
        elif name == "AccountWeb":
            body = b""
            raw = (
                request.query
                if request.path == "/support/reqemail.asp"
                else request.body.decode()
            )
            data.pairs = parse_qsl(raw, max_num_fields=100, errors="strict")
        elif name == "DLS1":
            if request.path == "/download":
                body = b""
                data.pairs = parse_qsl(
                    request.body.decode(),
                    keep_blank_values=True,
                    errors="strict",
                    max_num_fields=64,
                )
        else:
            if name == "PublicAPI":
                import json

                body = b""
                if request.method == "POST" and request.path == "/v1/claims":
                    try:
                        obj = json.loads(request.body)
                        if isinstance(obj, dict):
                            data.claim = obj
                    except (ValueError, RecursionError):
                        pass
            data.pairs = parse_qsl(
                request.query,
                keep_blank_values=True,
                errors="replace" if name == "PokemonGameSync" else "strict",
                max_num_fields=32
                if name in ("BFMC", "PokemonGameSync", "PublicAPI")
                else 64,
            )
            if (
                name == "PokemonGameSync"
                and dict(data.pairs).get("p") == "account.createdata"
            ):
                value = body.strip(bytes(1)).strip()
                if value.isdigit() and len(value) <= 10:
                    data.pid = int(value)
    except (ValueError, ET.ParseError):
        data.pairs = None
    return request.model_copy(update={"query": "", "body": body}), data


def exchange(name, request, call):
    if name == "AccountWeb" and len(request.body) > 16384:
        return Response(status=413)
    reply = call(*prepare(name, request))
    if name == "Crysis2":
        from frontends.gateway.crysis import render

        return render(reply)
    return reply
