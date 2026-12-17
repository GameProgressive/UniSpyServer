from core.settings import runtime_options
import re
from xml.etree import ElementTree

from core.contracts.electronic_arts.resources import (
    _ATOM,
    _BINARY,
    _HEADER_BUDGET,
    _PRIVATE,
    _ROOTS,
    _TERMS,
    _spec,
)
from core.contracts.gateway import Response

from . import crysis_codec as codec


def _material(target: str) -> tuple[bytes, bytes]:
    if target not in _PRIVATE:
        return b"", b""
    prefix = "UNISPY_CRYSIS2_" + _PRIVATE[target]
    key = bytes.fromhex(runtime_options.get(prefix + "_KEY_HEX", ""))
    salt = bytes.fromhex(runtime_options.get(prefix + "_SALT_HEX", ""))
    if len(key) != 37 or len(salt) != 37:
        raise ValueError("Invalid resource settings")
    return key, salt


def _validate(name: str, data: bytes) -> None:
    plain = data.decode()
    if "\0" in plain:
        raise ValueError("NUL in resource")
    if _TERMS.fullmatch(name):
        version, _, body = plain.partition("\n")
        match = re.fullmatch(r"VERSION:\s*([0-9]+)\s*", version)
        if not match or not 1 <= int(match[1]) <= 0xFFFFFFFF or not body.strip():
            raise ValueError("Invalid terms")
        return
    if "<!DOCTYPE" in plain:
        raise ValueError("Unexpected document type")
    try:
        root = ElementTree.fromstring(plain)
    except ElementTree.ParseError as exc:
        raise ValueError("Invalid XML") from exc
    expected = _ROOTS.get(name, "feed")
    if root.tag.rsplit("}", 1)[-1] != expected:
        raise ValueError("Invalid root element")
    if expected == "feed":
        # The native menu assumes the first Atom entry can be shown immediately.
        if not len(root) or root[0].tag != _ATOM + "entry":
            raise ValueError("Missing Atom entry")
        fields = {
            node.tag.rsplit("}", 1)[-1]
            for node in root[0]
            if node.text and node.text.strip()
        }
        if not {"title", "summary"} <= fields:
            raise ValueError("Missing Atom fields")


def render(reply: Response) -> Response:
    name = reply.headers.pop("X-UniSpy-Resource", "")
    mode = reply.headers.pop("X-UniSpy-Encoding", "")
    if not name or reply.status != 200:
        return reply
    try:
        limit, max_plain, media = _spec(name)
        body = reply.body
        if mode in {"source", "generated"}:
            if len(body) > max_plain:
                raise ValueError
            _validate(name, body)
            body = (
                codec.protect(body, *_material(name), level=0)
                if mode == "generated"
                else codec.protect(body, *_material(name))
            )
        elif mode == "published":
            if len(body) > limit - _HEADER_BUDGET:
                raise ValueError
            decoded = (
                codec.unprotect(body, *_material(name), max_plain)
                if media == _BINARY
                else body
            )
            _validate(name, decoded)
        if len(body) > limit - _HEADER_BUDGET:
            raise ValueError
        return reply.model_copy(update={"body": body})
    except ValueError:
        return Response(status=503)
