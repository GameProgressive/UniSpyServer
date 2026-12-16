"""GameSpy relay v1 datagram layout. No network or parser dependencies."""

import struct

type Role = tuple[int, int]
ALPN = "unispy-relay/1"
MAGIC = bytes.fromhex("fdfc1e666ab2")
HELLO, READY, NAT, GAME, FRAGMENT = range(5)
AUTO, PATH, AVAILABLE = range(5, 8)
HEADER = struct.Struct("!BIB")  # kind, NATNEG cookie, client index


PREFIX = b"\x00USP"
HEAD = struct.Struct("!4sIBQ")
PROBE, ACK = 8, 9
