"""Decode public SOAP once and render named JSON fields on the frontend."""

from xml.etree import ElementTree as ET

from core.contracts.gateway import Request
from core.contracts.soap import SoapDebug
from frontends.library.transport.soap import SoapCommand


def capture_headers(snapshot: SoapDebug, client) -> None:
    """Preserve repeated headers only inside the diagnostic object."""
    from email.message import Message

    http = getattr(getattr(client, "connection", None), "handler", None)
    headers = getattr(http, "headers", None)
    if isinstance(headers, Message):
        snapshot.raw_request["header_items"] = [
            [key, value] for key, value in headers.raw_items()
        ]


def capture_packet(packet: Request) -> SoapDebug | None:
    from core.configs import CONFIG

    if not CONFIG.frontend.forward_raw_request:
        return None
    raw = packet.model_dump(mode="json", exclude={"body"})
    try:
        raw["body"] = packet.body.decode("utf-8")
    except UnicodeDecodeError:
        from base64 import b64encode

        raw["body_base64"] = b64encode(packet.body).decode("ascii")
    return SoapDebug(raw_request=raw, command_name="")


def operation(
    body: bytes,
    *,
    limit: int = 2 * 1024**2,
    allow_body: bool = False,
    strict: bool = False,
    actions: set[str] | None = None,
) -> SoapCommand:
    if len(body) > limit:
        raise ValueError
    xml = body.decode()
    if (
        "<!DOCTYPE" in xml
        or "<!ENTITY" in xml
        or chr(0) in xml
        or (strict and "<!" in xml)
    ):
        raise ValueError
    root = ET.fromstring(xml)
    for index, node in enumerate(root.iter()):
        if index >= 16384:
            raise ValueError
        node.tag = node.tag.rsplit("}", 1)[-1]
    if actions is not None:
        matches = [n for n in root.iter() if n.tag in actions]
        if len(matches) != 1:
            return SoapCommand()
        root = matches[0]
    elif root.tag == "Envelope":
        bodies = root.findall("Body")
        if len(bodies) != 1 or len(bodies[0]) != 1:
            raise ValueError
        root = bodies[0][0]
    elif allow_body and root.tag == "Body" and len(root) == 1:
        root = root[0]

    def fields(parent: ET.Element, depth: int) -> dict:
        if depth > 64:
            raise ValueError
        result = {}
        for child in parent:
            value = fields(child, depth + 1) if len(child) else child.text or ""
            if child.tag in result:
                previous = result[child.tag]
                if not isinstance(previous, list):
                    previous = result[child.tag] = [previous]
                previous.append(value)
            else:
                result[child.tag] = value
        return result

    return SoapCommand(command_name=root.tag, request_dict=fields(root, 0))


def render(parent: ET.Element, fields: dict) -> None:
    for name, value in fields.items():
        for item in value if isinstance(value, list) else [value]:
            child = ET.SubElement(parent, name)
            if isinstance(item, dict):
                render(child, item)
            elif isinstance(item, bool):
                child.text = str(item).lower()
            elif item is not None:
                child.text = str(item)


def credentials(
    command: SoapCommand, wrapper: str, certificate: str, proof: str, game: str
) -> dict:
    from frontends.library.transport.soap import object_field, uint

    data = object_field(command.request_dict, wrapper)
    fields = data.pop(certificate, None)
    challenge = data.pop(proof, None)
    game_id = None if command.command_name == "GetPlacedOrder" else uint(data, game)
    data.pop(game, None)
    return {
        "command_name": command.command_name,
        "request_dict": data,
        "game_id": game_id,
        "certificate": fields,
        "proof": challenge,
    }
