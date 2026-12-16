import socket
import subprocess
import sys
from contextlib import closing

from .sdk_contract_tests import availability, init


def listen(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", port))
    sock.settimeout(2)
    return sock


def main():
    with closing(listen(27900)) as qr, closing(listen(27901)) as nn:
        cases = [("st_highscore", [])]
        for index in ("0", "1"):
            cases.extend([("gmtest", [index]), ("gmtest", [index, "socket"])])
        for game, args in cases:
            with subprocess.Popen([sys.argv[1], game, *args]) as client:
                for sock in [qr] + [nn] * (2 + len(args) if args else 0):
                    raw, addr = sock.recvfrom(1024)
                    reply = availability(raw) if sock is qr else init(raw, addr)
                    assert isinstance(reply, bytes)
                    print(raw.hex(), reply.hex(), flush=True)
                    sock.sendto(reply, addr)
                if client.wait(timeout=3):
                    raise RuntimeError((game, client.returncode))


if __name__ == "__main__":
    main()
