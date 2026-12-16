"""Control-plane client. Only a configured relay may allocate a channel address."""

from core.settings import runtime_options
import json
import socket
from ipaddress import IPv4Address, IPv4Network
from urllib.parse import urlsplit

import httpx

from core.contracts.relay import CreateRelay, address, token

_PRIVATE = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def _private_server(host: str) -> IPv4Address:
    # Pin the resolved address for the actual POST, including Compose service names.
    allow_private = runtime_options.get("UNISPY_URS_ALLOW_PRIVATE_HTTP") == "1"
    address = IPv4Address(socket.gethostbyname(host) if allow_private else host)
    if not address.is_loopback and not (
        allow_private and any(address in network for network in _PRIVATE)
    ):
        raise ValueError("Remote relay control requires HTTPS")
    return address


def post_allocation(request: CreateRelay) -> tuple[int, str, int] | None:
    base = runtime_options.get("UNISPY_URS_API_URL", "").rstrip("/")
    if not base:
        return None
    try:
        url = urlsplit(base)
        if (
            not url.hostname
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
        ):
            return None
        if url.scheme != "https":
            if url.scheme != "http":
                return None
            addr = _private_server(url.hostname)
            base = f"http://{addr}:{url.port or 80}{url.path}"
        with httpx.stream(
            "POST",
            base + "/v1/sessions",
            json=request.model_dump(exclude_none=True),
            headers={"Authorization": "Bearer " + token()},
            timeout=2,
            trust_env=False,
        ) as response:
            response.raise_for_status()
            payload = bytearray()
            for chunk in response.iter_bytes(chunk_size=8192):
                if len(payload) + len(chunk) > 65536:
                    return None
                payload.extend(chunk)
        result = json.loads(payload)
        key = int(result["relay_key"])
        ip, port = address(result["relay_addr"])
        if (
            0 < key <= 0xFFFFFFFF
            and result["kind"] == request.kind
            and result["label"] == request.label
        ):
            return key, ip, port
    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        pass
    return None
