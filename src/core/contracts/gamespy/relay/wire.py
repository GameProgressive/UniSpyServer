"""GameSpy relay v1 datagram layout. No network or parser dependencies."""

import struct

type Role = tuple[int, int]
ALPN = "unispy-relay/1"
MAGIC = bytes.fromhex("fdfc1e666ab2")
HELLO, READY, NAT, GAME, FRAGMENT = range(5)
AUTO, PATH, AVAILABLE = range(5, 8)
HEADER = struct.Struct("!BIB")  # kind, NATNEG cookie, client index


PEER_VERSION = b"Q1"
PROBE, ACK = 8, 9
