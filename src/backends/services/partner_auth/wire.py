"""UniSpy Ed25519 resolver v1. Only operator-configured endpoints receive tokens."""

from core.settings import runtime_options
import base64
import hashlib
import hmac
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Literal
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

import core.contracts.base as core
from core.contracts.partner_auth import ResolveRequest, ResolveResponse

from . import requests as models

KEY_ID_HEADER = "x-unispy-partner-auth-key-id"
SIGNATURE_HEADER = "x-unispy-partner-auth-signature"
TIMESTAMP_HEADER = "x-unispy-partner-auth-timestamp"
MAX_RESOLVER_BODY_BYTES = 16 * 1024
_CLOCK_SKEW = 300
_TIMEOUT = 0.750
_REQUEST = b"partner-auth.resolve.request.v1"
_RESPONSE = b"partner-auth.resolve.response.v1"


class WireError(ValueError):
    """Safe to map to an HTTP status without exposing resolver credentials."""

    def __init__(self, status_code: int = 401):
        super().__init__("Partner authentication failed")
        self.status_code = status_code


def opaque_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _key_id(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", value):
        raise WireError()
    return value.lower()


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    value = value.strip()
    if not (0 < len(value) <= 128):
        raise WireError()
    if re.fullmatch(r"(?:[0-9A-Fa-f]{2})+", value):
        return bytes.fromhex(value)
    try:
        decoded = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        )
    except ValueError:
        raise WireError() from None
    if value not in (_encode(decoded), base64.b64encode(decoded).decode("ascii")):
        raise WireError()
    return decoded


def _check_point(encoded: bytes) -> None:
    # Mirror dalek verify_strict for both the verification key and signature R.
    # On Ed25519, small-order points have y = 0, ±1 or y(2P) = 0. The last
    # case reduces to d*y^4 + 2*y² - 1 = 0 using the Edwards doubling formula.
    if len(encoded) != 32:
        raise WireError()
    p = 2**255 - 19
    y = int.from_bytes(encoded, "little") & ((1 << 255) - 1)
    if y >= p or y in (0, 1, p - 1):
        raise WireError()
    square = y * y % p
    d = -121665 * pow(121666, -1, p) % p
    if (d * square * square + 2 * square - 1) % p == 0:
        raise WireError()
    # Reject non-points before handing the public data to the crypto backend.
    if pow((square - 1) * (1 + d * square), (p - 1) // 2, p) != 1:
        raise WireError()


class SigningKey:
    def __init__(self, key_id: str, private_key: str):
        self.key_id = _key_id(key_id)
        raw = _decode(private_key)
        if len(raw) not in (32, 64):
            raise WireError()
        self._key = Ed25519PrivateKey.from_private_bytes(raw[:32])
        if len(raw) == 64 and self._key.public_key().public_bytes_raw() != raw[32:]:
            raise WireError()

    @classmethod
    def from_config(
        cls, purpose: Literal["REQUEST", "RESPONSE"] = "REQUEST"
    ) -> "SigningKey":
        prefix = f"UNISPY_PARTNER_AUTH_RESOLVER_{purpose}_"
        try:
            return cls(
                runtime_options[prefix + "KEY_ID"],
                runtime_options[prefix + "PRIVATE_KEY"],
            )
        except (KeyError, WireError):
            raise WireError(503) from None

    def public_key_base64(self) -> str:
        return _encode(self._key.public_key().public_bytes_raw())

    def sign(self, context: bytes, body: bytes) -> dict[str, str]:
        if len(body) > MAX_RESOLVER_BODY_BYTES:
            raise WireError(413)
        timestamp = str(time.time_ns() // 1_000_000_000)
        signature = self._key.sign(b"\n".join((context, timestamp.encode(), body)))
        return {
            "content-type": "application/json",
            KEY_ID_HEADER: self.key_id,
            TIMESTAMP_HEADER: timestamp,
            SIGNATURE_HEADER: _encode(signature),
        }


class PublicKey:
    def __init__(
        self,
        key_id: str,
        public_key: str,
        not_before_unix_micros: int | None = None,
        not_after_unix_micros: int | None = None,
    ):
        self.key_id = _key_id(key_id)
        raw = _decode(public_key)
        _check_point(raw)
        self.key = Ed25519PublicKey.from_public_bytes(raw)
        self.not_before = not_before_unix_micros
        self.not_after = not_after_unix_micros

    def active(self, micros: int) -> bool:
        return (self.not_before is None or micros >= self.not_before) and (
            self.not_after is None or micros < self.not_after
        )


def _verify(
    context: bytes, headers: Mapping[str, str], body: bytes, keys: Sequence[PublicKey]
) -> PublicKey:
    if len(body) > MAX_RESOLVER_BODY_BYTES:
        raise WireError(413)
    fields: dict[str, str] = {}
    for name, value in headers.items():
        name = name.lower()
        if name in (KEY_ID_HEADER, TIMESTAMP_HEADER, SIGNATURE_HEADER):
            if name in fields:
                raise WireError()
            fields[name] = value.strip()
    key_id = _key_id(fields.get(KEY_ID_HEADER, ""))
    timestamp = fields.get(TIMESTAMP_HEADER, "")
    if not re.fullmatch(r"[+-]?[0-9]{1,19}", timestamp):
        raise WireError()
    now = time.time_ns() // 1000
    if abs(now // 1_000_000 - int(timestamp)) > _CLOCK_SKEW:
        raise WireError()
    matches = [key for key in keys if key.key_id == key_id]
    if len(matches) != 1 or not matches[0].active(now):
        raise WireError()
    signature = _decode(fields.get(SIGNATURE_HEADER, ""))
    if len(signature) != 64:
        raise WireError()
    _check_point(signature[:32])
    message = b"\n".join((context, str(int(timestamp)).encode(), body))
    try:
        matches[0].key.verify(signature, message)
    except InvalidSignature:
        raise WireError() from None
    return matches[0]


def _unique_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(fields)
    if len(result) != len(fields):
        raise ValueError("duplicate field")
    return result


def sign_request(
    request: ResolveRequest, key: SigningKey
) -> tuple[bytes, dict[str, str]]:
    # This caller is a server, without a game socket. Identify its signing key
    # and advertised endpoint. These fields are never authorization inputs.
    info = core.ClientInfo(
        server_id=uuid5(NAMESPACE_URL, "partner-auth:" + key.key_id),
        client_ip=runtime_options.get("UNISPY_PARTNER_AUTH_SOURCE_IP", "127.0.0.1"),
        client_port=int(runtime_options.get("UNISPY_PARTNER_AUTH_SOURCE_PORT", "8080")),
    )
    body = (
        models.ResolveRequest(info=info, data=request)
        .model_dump_json(exclude_none=True)
        .encode("utf-8")
    )
    return body, key.sign(_REQUEST, body)


def verify_request(
    headers: Mapping[str, str],
    body: bytes,
    keys: Sequence[PublicKey],
    claim_nonce: Callable[[str, int], bool],
) -> ResolveRequest:
    """Authenticate the original bytes, then atomically reserve a replay key."""
    key = _verify(_REQUEST, headers, body, keys)
    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_fields)
        # The nonce factory is for clients only. Never invent a nonce on receipt.
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("data"), dict)
            or "nonce" not in data["data"]
        ):
            raise ValueError("missing nonce")
        request = models.ResolveRequest.model_validate(data).data
    except (ValueError, RecursionError):
        raise WireError(400) from None
    digest = hashlib.sha256(
        key.key.public_bytes_raw() + request.nonce.encode()
    ).hexdigest()
    # A timestamp at the future edge stays valid for twice the allowed skew.
    if not claim_nonce(f"unispy:partner-auth:nonce:{digest}", 2 * _CLOCK_SKEW + 1):
        raise WireError()
    return request


def sign_response(
    response: ResolveResponse, key: SigningKey
) -> tuple[bytes, dict[str, str]]:
    body = response.model_dump_json(
        include=set(ResolveResponse.model_fields), exclude_none=True
    ).encode("utf-8")
    return body, key.sign(_RESPONSE, body)


def verify_response(
    headers: Mapping[str, str],
    body: bytes,
    keys: Sequence[PublicKey],
    request: ResolveRequest,
) -> ResolveResponse | None:
    _verify(_RESPONSE, headers, body, keys)
    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_fields)
        response = ResolveResponse.model_validate(data)
    except (ValueError, RecursionError):
        raise WireError(502) from None
    if response.nonce != request.nonce or not hmac.compare_digest(
        response.token_hash, opaque_token_hash(request.authtoken)
    ):
        raise WireError()
    if response.expires_at <= time.time_ns() // 1_000_000_000:
        return None
    return response


def resolve(
    url: str,
    request: ResolveRequest,
    response_keys: Sequence[PublicKey],
    signing_key: SigningKey | None = None,
) -> ResolveResponse | None:
    """POST to a trusted registry entry. Never accept URLs from player requests."""
    try:
        target = urlsplit(url)
        if (
            target.scheme not in ("http", "https")
            or not target.hostname
            or target.username is not None
            or target.query
            or target.fragment
            or "\\" in url
            or any(ord(c) < 33 or ord(c) == 127 for c in url)
        ):
            raise WireError(503)
    except ValueError:
        raise WireError(503) from None
    if not any(key.active(time.time_ns() // 1000) for key in response_keys):
        raise WireError(503)
    body, headers = sign_request(request, signing_key or SigningKey.from_config())
    headers["accept-encoding"] = "identity"
    try:
        with httpx.Client(
            trust_env=False, follow_redirects=False, timeout=_TIMEOUT
        ) as client:
            deadline = time.monotonic() + _TIMEOUT
            with client.stream("POST", url, headers=headers, content=body) as reply:
                if reply.status_code == 404:
                    return None
                if (
                    not reply.is_success
                    or reply.headers.get("content-encoding", "identity") != "identity"
                ):
                    raise WireError(502)
                if (
                    int(reply.headers.get("content-length", "0"))
                    > MAX_RESOLVER_BODY_BYTES
                ):
                    raise WireError(502)
                payload = bytearray()
                for chunk in reply.iter_raw():
                    if (
                        len(payload) + len(chunk) > MAX_RESOLVER_BODY_BYTES
                        or time.monotonic() > deadline
                    ):
                        raise WireError(502)
                    payload.extend(chunk)
                return verify_response(
                    reply.headers, bytes(payload), response_keys, request
                )
    except WireError:
        raise
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        raise WireError(502) from None
