"""One stable capability per authorized session and connection generation."""

import hmac

import core.contracts.relay_requests as fnt
from core.settings import signing_key


def issue_grant(request: fnt.PathRequest) -> str:
    a, b = request.peers
    if (
        a.identity == b.identity
        or a.generation == b.generation
        or (a.ip, a.port) == (b.ip, b.port)
    ):
        return ""
    for peer in request.peers:
        if (
            not peer.ready
            or not peer.consent
            or peer.ip.is_multicast
            or peer.ip.is_unspecified
            or str(peer.ip) == "255.255.255.255"
        ):
            return ""
    material = b"unispy-peer/1\0" + request.model_dump_json().encode()
    try:
        key = signing_key("RELAY")
    except ValueError:
        return ""
    return hmac.digest(key, material, "sha256").hex()


def authorize(request: fnt.PathRequest) -> str:
    """Keep v1 direct-path grants gated by the existing negotiation policy."""
    from core.settings import runtime_options

    if runtime_options.get("UNISPY_NATNEG_MODE", "auto") != "auto":
        return ""
    return issue_grant(request)
