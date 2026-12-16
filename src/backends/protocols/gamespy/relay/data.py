"""One stable capability per authorized session and connection generation."""

import hmac
import os

import core.contracts.gamespy.relay.requests as fnt
from core.contracts.listeners import rpc_token


def authorize(request: fnt.PathRequest) -> str:
    if os.getenv("UNISPY_NATNEG_MODE", "auto") != "auto":
        return ""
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
    material = b"unispy-peer/1\\0" + request.model_dump_json().encode()
    return hmac.digest(rpc_token().encode(), material, "sha256").hex()
