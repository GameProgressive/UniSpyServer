"""UDP endpoint policy shared by direct replies and authorized relay deliveries."""

import socket
from ipaddress import ip_address
from threading import Lock

MAX_PAYLOAD = 65507


def send_datagram(sock: socket.socket, data: bytes, address: tuple) -> None:
    host, port = address[:2]
    if not 1 <= port <= 65535 or len(data) > MAX_PAYLOAD:
        return
    ip = ip_address(host)
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if ip.is_unspecified or ip.is_multicast or str(ip) == "255.255.255.255":
        return
    sock.sendto(data, address)


class Bindings:
    """Only allow a registered source socket from the requesting service."""

    def __init__(self):
        self._lock = Lock()
        self._loggers = {}
        self._sockets: dict[tuple[str, str, str, int], socket.socket] = {}

    def logger(self, sock):
        with self._lock:
            return self._loggers.get(sock)

    def bind(self, family: str, module: str, sock: socket.socket, logger=None):
        host, port = sock.getsockname()[:2]
        key = (family, module, host, port)
        with self._lock:
            self._sockets[key] = sock
            self._loggers[sock] = logger

        def release():
            with self._lock:
                self._loggers.pop(sock, None)
                if self._sockets.get(key) is sock:
                    del self._sockets[key]

        return release

    def lookup(self, family: str, module: str, ip: str, port: int):
        wildcard = "::" if ":" in ip else "0.0.0.0"
        with self._lock:
            return self._sockets.get((family, module, ip, port)) or self._sockets.get(
                (family, module, wildcard, port)
            )
