"""Address observation policy shared by all Mangler commands."""

from ipaddress import IPv4Address


def observed_peer(address: str) -> IPv4Address | None:
    try:
        peer = IPv4Address(address)
    except ValueError:
        return None
    if peer.is_unspecified or peer.is_multicast or int(peer) == 0xFFFFFFFF:
        return None
    return peer
