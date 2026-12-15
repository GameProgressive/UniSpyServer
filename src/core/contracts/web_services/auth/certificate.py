"""GameSpy SDK login certificate fields and proof commitment."""

import hashlib
import secrets
from struct import pack


def server_data(peer_private: bytes) -> str:
    """The SDK hashes the minimal big-endian private exponent with MD5.

    Bind a verifier for that proof to the signed opaque field. No private peer
    key or plaintext proof has to be persisted in the frontend or backend.
    """
    nonce = secrets.token_bytes(96)
    proof = hashlib.md5(peer_private.lstrip(b"\x00")).digest()
    return (nonce + hashlib.sha256(nonce + proof).digest()).hex()


def signed_data(certificate: dict[str, str]) -> bytes:
    fields = {key.lower(): value for key, value in certificate.items()}
    numbers = (
        "length",
        "version",
        "partnercode",
        "namespaceid",
        "userid",
        "profileid",
        "expiretime",
    )
    return (
        pack("<7I", *(int(fields[key]) for key in numbers))
        + fields["profilenick"].encode("ascii")
        + fields["uniquenick"].encode("ascii")
        + fields.get("cdkeyhash", "").encode("ascii")
        + bytes.fromhex(fields["peerkeymodulus"])
        + bytes.fromhex(fields["peerkeyexponent"]).lstrip(b"\0")
        + bytes.fromhex(fields["serverdata"])
    )
