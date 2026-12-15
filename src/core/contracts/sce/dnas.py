"""Regional DNAS v2/v2.5 envelope and challenge layouts."""

from dataclasses import dataclass
from hashlib import sha1, sha256

from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives.asymmetric import padding, rsa, utils
from cryptography.hazmat.primitives.ciphers import Cipher, modes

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
    request: bytes, material: Material, key: rsa.RSAPrivateKey, prefix: str
) -> tuple[bytes, bytes, bytes]:
    token = prefix.encode("ascii") + sha256(request).hexdigest()[:7].encode()
    challenge = request[0x110:0x130]
    nonce = sha256(b"unispy-e8-nonce" + token).digest()
    signature = key.sign(
        token.ljust(0x75, b"\0"), padding.PKCS1v15(), utils.NoDigestInfo()
    )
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
    return (
        wrap(request, template.ljust(0x148, b"\0"), material, generated=True),
        token,
        challenge,
    )


def others(request: bytes, challenge: bytes, short_tail: bytes | None = None) -> bytes:
    header = request[:3] + bytes([request[3] + 5]) + challenge
    body = bytes(0x82) if short_tail is None else b"\x01\0\0\0\x20" + short_tail
    return header + len(body).to_bytes(4) + body
