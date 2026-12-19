"""Common QUIC relay payload kinds. The v1 adapter owns its NATNEG header."""

ALPN = "unispy-relay/2"
HELLO, READY, GAME, FRAGMENT = 0, 1, 3, 4
PROBE, ACK = 8, 9
