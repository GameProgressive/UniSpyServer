"""Certificate and datagram configuration shared by QUIC listeners."""

from pathlib import Path

from aioquic.quic.configuration import QuicConfiguration


def configuration(client, alpn: str):
    return QuicConfiguration(
        is_client=client,
        alpn_protocols=[alpn],
        max_datagram_frame_size=1200,
        idle_timeout=35,
    )


def read_key(path):
    key = bytes.fromhex(Path(path).read_text().strip())
    if len(key) != 32:
        raise ValueError("Expected a 32-byte hex relay key")
    return key
