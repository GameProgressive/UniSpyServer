"""Verify UniSpy's RFC 9449 proof profile. Replay storage belongs to the caller."""

import base64
import hashlib
import json
import re
import time
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def encoded(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def verify(proof, target, *, method="POST", token=None, nonce=None, **fields):
    if not isinstance(proof, str) or len(proof) > 4096:
        raise ValueError("Invalid proof")
    header = jwt.get_unverified_header(proof)
    key = header["jwk"]
    if (
        header.get("typ") != "dpop+jwt"
        or header.get("alg") != "EdDSA"
        or set(header) != {"alg", "typ", "jwk"}
        or not isinstance(key, dict)
        or set(key) != {"kty", "crv", "x"}
        or key["kty"] != "OKP"
        or key["crv"] != "Ed25519"
        or not re.fullmatch(r"[A-Za-z0-9_-]{43}", key["x"])
    ):
        raise ValueError("Invalid proof header")
    raw = base64.urlsafe_b64decode(key["x"] + "=")
    if encoded(raw) != key["x"]:
        raise ValueError("Invalid public key")
    jkt = encoded(
        hashlib.sha256(
            json.dumps(key, sort_keys=True, separators=(",", ":")).encode()
        ).digest()
    )
    claims = jwt.decode(
        proof,
        Ed25519PublicKey.from_public_bytes(raw),
        algorithms=["EdDSA"],
        options={"require": ["jti", "iat"]},
        leeway=5,
    )
    if type(claims["iat"]) is not int or not -5 <= time.time() - claims["iat"] <= 60:
        raise ValueError("Expired proof")
    if token is not None:
        fields["ath"] = encoded(hashlib.sha256(token.encode("ascii")).digest())
    if nonce is not None:
        fields["nonce"] = nonce
    fields.update(htm=method, htu=target)
    if any(claims.get(k) != v for k, v in fields.items()):
        raise ValueError("Proof mismatch")
    return jkt, UUID(claims["jti"])
