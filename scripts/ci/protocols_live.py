"""Exercise the real, split frontend/backend deployment with disposable credentials."""

from core.settings import runtime_options
import socket
import ssl
from contextlib import ExitStack
from struct import pack

import requests

from core.contracts.electronic_arts.frames import HEADER, decode, encode

HOST = "127.0.0.1"


def get(port, path, status=200, **options):
    response = requests.get(
        f"http://{HOST}:{port}{path}", timeout=5, allow_redirects=False, **options
    )
    assert response.status_code == status, (port, path, response.status_code)
    return response


def connect(port):
    return socket.create_connection((HOST, port), timeout=5)


def tls(port):
    from frontends.library.network.tls.identity import CERTIFICATE_PEM

    ctx = ssl.create_default_context(cadata=CERTIFICATE_PEM.decode("ascii"))
    return ctx.wrap_socket(connect(port), server_hostname=HOST)


def read(sock, count):
    data = bytearray()
    while len(data) < count:
        packet = sock.recv(count - len(data))
        assert packet, "Connection closed early"
        data.extend(packet)
    return bytes(data)


def ea_frame(sock):
    header = read(sock, HEADER.size)
    return decode(header + read(sock, HEADER.unpack(header)[2] - HEADER.size))


def udp(port, body):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5)
        sock.connect((HOST, port))
        sock.send(body)
        return sock.recv(65535), sock.getsockname()[1]


def ea():
    for port, theater in ((18270, 18275), (18051, 18056)):
        with tls(port) as sock:
            message = encode("fsys", 1, {"TXN": "Hello", "TID": 7})
            sock.sendall(message[:8])
            sock.sendall(message[8:])
            hello = ea_frame(sock)
            assert hello.tid == "7" and hello.get("theaterPort") == str(theater)
        ping = encode("PING", 75, {"TID": 3})
        assert udp(theater, ping)[0] == ping
    with connect(18056) as host, connect(18275) as player:
        host.sendall(
            encode("CGAM", 75, {"TID": 3, "UGID": "live", "PORT": 1234, "NAME": "Live"})
        )
        gid = ea_frame(host).get("GID")
        assert gid
        request = encode("EGAM", 75, {"TID": 4, "GID": gid, "UID": 8})
        player.sendall(ping + request[:5])
        assert ea_frame(player).kind == "PING"
        player.sendall(request[5:])
        assert ea_frame(player).kind == "EGAM" and ea_frame(player).kind == "EGEG"
        assert ea_frame(host).kind == "EGRQ"
    print("PASS EA FESL TLS, Theater TCP/UDP and cross-connection join")
    with tls(42127) as sock:
        command = bytes.fromhex("000000050001000000000001")
        expected = bytes.fromhex(
            "0025000500010000100000018649320600da1b3503a2fcf4010a3132372e302e302e3100c2fcb4008f920500ce58f50001"
        )
        sock.sendall(command[:7])
        sock.sendall(command[7:] + command)
        assert read(sock, 2 * len(expected)) == expected * 2
    with connect(8099) as sock:
        sock.sendall(b"GET /webdata/pc/permissions.xml HTTP/1.0\n\n")
        with sock.makefile("rb") as data:
            assert b"<permissions" in data.read()
    response = requests.post(
        f"http://{HOST}:8099/~steven/telemetry/filestore.php",
        params={
            "filename": "stats",
            "client": "a",
            "platform": "pc",
            "isserver": 1,
            "append": 1,
            "session2": "t",
        },
        data=iter([b"abc", b"\xff"]),
        timeout=5,
    )
    assert response.status_code == 200
    with ExitStack() as stack:
        sockets = [
            stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            for _ in range(4)
        ]
        for offset, sock in enumerate(sockets):
            sock.bind((HOST, 29100 + offset))
            sock.settimeout(5)
        sockets[0].sendto(
            bytes.fromhex("003d5af04753000744446d60444444440c014444"), (HOST, 4321)
        )
        assert [sock.recvfrom(100)[1][1] for sock in sockets] == list(range(4321, 4325))
    print("PASS C&C four UDP source ports, Crysis 2 binary HTTP and Blaze TLS")


def sony():
    for port in (10071, 10075, 10078, 10079):
        with connect(port) as sock:
            sock.sendall(pack("<BHHH", 0x24, 4, 0, 108))
            assert read(sock, 11) == pack("<BHHH4x", 0x25, 8, 108, 1)
    get(8171, "/universe/status?app_id=10724", 401)
    get(
        8171,
        "/universe/status?app_id=10724",
        headers={
            "Authorization": "Bearer " + runtime_options["UNISPY_MUIS_HTTP_TOKEN"]
        },
    )
    ping = b"\x05\x04\0ping"
    assert udp(10079, ping)[0] == ping
    reply, port = udp(10070, bytes(4))
    assert reply == socket.inet_aton(HOST) + pack(">H", port)
    print("PASS MUIS, MAS, MLS, DME TCP framing and DME UDP NAT")
    with tls(31313) as sock:
        assert read(sock, 17) == pack("<BHHQI", 3, 0, 17, 0, 15)
        sock.sendall(pack("<BHHQ", 0, 1, 13, 10))
        assert read(sock, 13) == pack("<BHHQ", 1, 1, 13, 10)
    response = get(
        10058,
        "/WARHAWK_SVML/index.jsp?languageID=3",
        302,
        headers={"x-svomac": "0123456789abcdef0123456789abcdef"},
    )
    assert response.headers["x-svomac"] == "e5715200f0f3ad96bef144761bbaa674"
    assert response.cookies["LangID"] == "3"
    get(18111, "/dnas/titles", 403)
    print("PASS NP TLS handshake, SVO redirect and language cookie")


def publishers():
    assert udp(5121, b"BMST\x01\x14")[0] == b"BMSR\0\0"
    assert (
        get(
            8112, "/levels/dir_list.txt", headers={"Host": "www.thugonline.com"}
        ).content
        == b"Community\r\n"
    )
    assert (
        get(
            8113, "/gamespy/web/motd/1073/english", headers={"Host": "www.team17.com"}
        ).content
        == b"Welcome to UniSpy.\r\n"
    )
    get(8101, "/lostpassword.aspx")
    get(8085, "/motd/vercheck.asp?productid=1&versionuniqueid=1")
    get(8084, "/BFMC/Stats/getplayerinfo.aspx?pid=1")
    get(8083, "/catalogservice.svc")
    get(8102, "/BrigadesService.svc")
    get(8110, "/software/downtime.txt")
    print(
        "PASS NWMaster, Tony Hawk, Team17, AccountWeb, PT, BFMC, Direct2Game, Brigades and Arcade"
    )
    get(30720, "/v1/node", 401)
    assert (
        get(
            30720,
            "/v1/node",
            headers={
                "Authorization": "Bearer " + runtime_options["UNISPY_URS_API_TOKEN"]
            },
        ).json()["active_sessions"]
        == 0
    )
    assert get(8114, "/v1/stats/overview").json()["supportedGames"] > 0
    with get(8114, "/v1/events", stream=True) as events:
        assert b"event: ready" in events.raw.read(64)
    print("PASS URS authorization, public website statistics and event stream")


if __name__ == "__main__":
    ea()
    sony()
    publishers()
