import struct

HEADER = struct.Struct("!BIB")  # kind, NATNEG cookie, client index
