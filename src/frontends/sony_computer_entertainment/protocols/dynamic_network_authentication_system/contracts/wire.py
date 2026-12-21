"""Regional DNAS v2/v2.5 envelope and challenge layouts."""

import json
import re
from dataclasses import dataclass
from hashlib import sha1, sha256
from pathlib import Path

from cryptography.exceptions import InvalidTag, UnsupportedAlgorithm
from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives.ciphers import Cipher, modes

from core.contracts.gateway import Request, Response
from core.contracts.sony_computer_entertainment.dynamic_network_authentication_system import (
    Lookup,
)
from core.settings import runtime_options

from . import keys

CONNECT = (bytes.fromhex("01180000"), bytes.fromhex("01080000"))
OTHERS = (
    bytes.fromhex("01188001"),
    bytes.fromhex("01080001"),
    bytes.fromhex("01088008"),
)


@dataclass(frozen=True, repr=False)
class Material:
    envelope_key: bytes
    envelope_iv: bytes
    session_key: bytes
    session_block: bytes
    short_tail: bytes


def _encrypt(data: bytes, key: bytes, iv: bytes | None = None) -> bytes:
    mode = modes.ECB() if iv is None else modes.CBC(iv)
    cipher = Cipher(TripleDES(key * 3 if len(key) == 8 else key), mode).encryptor()
    return cipher.update(data) + cipher.finalize()


def wrap(
    request: bytes, template: bytes, material: Material, *, generated: bool = False
) -> bytes:
    if len(request) < 0x134 or len(template) < 0x148:
        raise ValueError("Incomplete DNAS connect")
    first = sha1(request[0x34:0x134], usedforsecurity=False).digest()
    second = sha1(request[0x48:0x134], usedforsecurity=False).digest()
    dynamic = second + first[:12]
    response = bytearray(template)
    response[0xC8:0xE8] = _encrypt(template[0xC8:0xE8], dynamic[:24], dynamic[24:])
    end = 0x120 if generated else 0x148
    response[0x28:end] = _encrypt(
        bytes(response[0x28:end]), material.envelope_key, material.envelope_iv
    )
    return bytes(response)


def connect(
    request: bytes, material: Material, token: bytes, signature: bytes
) -> bytes:
    challenge = request[0x110:0x130]
    nonce = sha256(b"unispy-e8-nonce" + token).digest()
    block = _encrypt(material.session_block, material.session_key)
    template = (
        request[:3]
        + b"\x05"
        + challenge
        + (0x120).to_bytes(4)
        + nonce
        + signature
        + block
    )
    return wrap(request, template.ljust(0x148, b"\0"), material, generated=True)


def others(request: bytes, challenge: bytes, short_tail: bytes | None = None) -> bytes:
    header = request[:3] + bytes([request[3] + 5]) + challenge
    body = bytes(0x82) if short_tail is None else b"\x01\0\0\0\x20" + short_tail
    return header + len(body).to_bytes(4) + body


def _read(name: str) -> bytes:
    path = runtime_options.get("UNISPY_SCE_DNAS_" + name + "_FILE")
    if not path:
        raise ValueError("Missing operator configuration")
    with Path(path).open("rb") as source:
        data = source.read(65537)
    if not 1 <= len(data) <= 65536:
        raise ValueError("Invalid operator configuration")
    return data


def material(*, generated: bool = False, short: bool = False) -> Material:
    data = json.loads(_read("MATERIAL"))
    if not isinstance(data, dict):
        raise TypeError("Invalid operator configuration")

    def field(name: str, size: int, required: bool = True) -> bytes:
        if not required:
            return b""
        value = data.get(name)
        if not isinstance(value, str) or len(value) != 2 * size:
            raise ValueError("Missing DNAS field")
        decoded = bytes.fromhex(value)
        if len(decoded) != size:
            raise ValueError("Invalid DNAS field")
        return decoded

    return Material(
        field("envelope_key", 24, not short),
        field("envelope_iv", 8, not short),
        field("session_key", 8, generated),
        field("session_block", 32, generated),
        field("short_tail", 32, short),
    )


def exchange(name, request: Request, send) -> Response:
    body = request.body
    data = Lookup()
    ready = None
    admin = request.path == "/dnas/titles" or request.path.startswith("/dnas/titles/")
    connect_request = request.path.endswith("_i-connect")
    if (
        admin
        and request.method == "DELETE"
        and not re.fullmatch("/dnas/titles/[0-9a-f]{16}", request.path)
    ):
        request = request.model_copy(update={"path": "/dnas/titles/"})
    if admin and request.method == "POST" and len(body) <= 65536:
        try:
            fields = json.loads(body)
            if not isinstance(fields, dict):
                raise ValueError
            if not isinstance(fields.get("title_id"), str) or not re.fullmatch(
                "[0-9a-f]{16}", fields["title_id"]
            ):
                raise ValueError
            pem = fields.pop("private_pem", None)
            if pem is not None:
                if (
                    fields.get("key_ref") != "explicit"
                    or not isinstance(pem, str)
                    or not isinstance(fields.get("title_id"), str)
                ):
                    raise ValueError
                data.sealed_key = keys.seal(fields["title_id"], pem.encode())
            clean = json.dumps(fields).encode()
        except (
            OSError,
            TypeError,
            KeyError,
            ValueError,
            RecursionError,
            UnsupportedAlgorithm,
        ):
            clean = b"{}"
        request = request.model_copy(update={"body": clean})
    if not admin and len(body) <= 65536:
        if connect_request and len(body) >= 0x134:
            data.kind = body[:4]
            data.title = body[44:52]
            if data.kind in CONNECT:
                data.challenge = body[272:304]
                data.fingerprint = sha256(body).hexdigest()[:7]
                try:
                    ready = material(generated=True)
                except (OSError, TypeError, ValueError, RecursionError):
                    pass
                data.can_generate = bool(
                    runtime_options.get("UNISPY_SCE_DNAS_MASTER_SEED_FILE")
                )
        elif not connect_request and len(body) >= 35:
            data.kind = body[:4]
            data.title = body[27:35]
            if len(body) >= 184:
                data.token_hash = sha256(body[56:64]).digest()
            elif len(body) >= 36 and data.kind in OTHERS[1:]:
                from frontends.verification.local import credential

                token_ref = credential("dnas", body[4:36].hex())
                if token_ref:
                    data.token_hash = bytes.fromhex(token_ref)
        request = request.model_copy(update={"body": b""})
    if not admin:
        import re

        if len(body) > 65536 or request.method != "POST":
            return Response(
                status=413 if len(body) > 65536 else 405,
                body=b"payload too large"
                if len(body) > 65536
                else b"method not allowed",
                headers={"content-type": "text/plain; charset=utf-8"},
            )
        match = re.fullmatch(r"/(us|gai|eu)-gw/v2\.5_(i-connect|others)", request.path)
        if not match:
            return Response(
                status=404,
                body=b"not found",
                headers={"content-type": "text/plain; charset=utf-8"},
            )
        data.region = match[1]
        data.endpoint = match[2].removeprefix("i-")
        if len(data.kind) == 4 and len(data.title) == 8:
            data.lookup = "template"
            if connect_request and data.kind in CONNECT:
                data.lookup = "issue"
            elif not connect_request and data.kind in OTHERS:
                data.lookup = "resume"
    data.title_id = data.title.hex()
    out = send(request, data)
    try:
        if out.layout == "connect" and ready is not None:
            token = (out.token_prefix + data.fingerprint).encode("ascii")
            key = keys.resolve(data.title.hex(), out.sealed_key or None)
            rendered = connect(body, ready, token, keys.issue_signature(key, token))
            data.token_hash = sha256(token).digest()
            data.sealed_key = out.sealed_key
            data.token_prefix = out.token_prefix
            out = send(request, data)
            if out.layout != "connect":
                raise ValueError("Session refused")
            from frontends.verification.local import remember

            remember("dnas", data.challenge.hex(), data.token_hash.hex())
            out.body = rendered
        elif out.layout == "template":
            out.body = wrap(body, out.body, material())
        elif out.layout == "follow":
            import hmac

            echoed = len(body) < 184
            if echoed and not hmac.compare_digest(body[4:36], out.body):
                raise ValueError("Session challenge mismatch")
            tail = (
                material(short=True).short_tail
                if echoed and data.kind == OTHERS[2]
                else None
            )
            out.body = others(body, out.body, tail)
        elif out.layout != "plain":
            raise ValueError("Invalid response")
    except (
        OSError,
        TypeError,
        ValueError,
        RecursionError,
        InvalidTag,
        UnsupportedAlgorithm,
    ):
        return Response(status=503, body=b"service unavailable")
    if out.status in (413, 503) and not out.body:
        return Response(
            status=out.status,
            body=b"service unavailable" if out.status == 503 else b"payload too large",
            headers={"content-type": "text/plain; charset=utf-8"},
        )
    if not admin and out.status == 200:
        out.headers["content-type"] = "image/gif"
    return Response.model_validate(
        out.model_dump(exclude={"layout", "token_prefix", "sealed_key"})
    )
