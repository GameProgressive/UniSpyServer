"""Exercise the public DWC sockets in the isolated direct-mode job."""

import base64
import hashlib
import json
import os
import re
import secrets
import socket
import struct
from pathlib import Path

import requests

from core.configs import CONFIG
from core.contracts.nintendo_wifi_connection.form import (
    decode_dwc_form,
    encode_dwc_form,
)
from core.contracts.nintendo_wifi_connection.services import ServiceName
from core.settings import runtime_options

HOST = "127.0.0.1"
PAYLOAD = bytes(range(256))


def call(
    port: int, path: str, method="GET", expected=200, **kwargs
) -> requests.Response:
    reply = requests.request(
        method,
        f"http://{HOST}:{port}{path}",
        timeout=5,
        allow_redirects=False,
        **kwargs,
    )
    assert reply.status_code == expected, (port, path.split("?")[0], reply.status_code)
    return reply


def account(action: str, **kwargs) -> dict[str, str]:
    body = encode_dwc_form({"action": action, **kwargs})
    return decode_dwc_form(call(8090, "/ac", "POST", data=body).content)


def read_gp(sock: socket.socket, marker: bytes) -> str:
    data = bytearray()
    while len(data) < 8192:
        chunk = sock.recv(2048)
        if not chunk:
            break
        data.extend(chunk)
        if marker in data and data.endswith(b"\\final\\"):
            return data.decode()
    raise AssertionError("Incomplete GP exchange")


def login() -> str:
    password = secrets.token_hex(16)
    created = account("acctcreate", passwd=password)
    assert created["returncd"] == "002"
    fields = {
        "userid": created["userid"],
        "passwd": password,
        "gamecd": "RMCP",
        "gsbrcd": "RMCJ1rojt0e",
    }
    grant = account("login", **fields)
    assert grant["returncd"] == "001"
    token, challenge = grant["token"], grant["challenge"]
    digest = hashlib.md5(challenge.encode()).hexdigest()

    def proof(first: str, second: str) -> str:
        plain = digest + " " * 48 + token + first + second + digest
        return hashlib.md5(plain.encode()).hexdigest()

    port = CONFIG.servers["PresenceConnectionManager"].listening_port
    with socket.create_connection((HOST, port), timeout=5) as gp:
        server = read_gp(gp, b"\\challenge\\").split("\\")[4]
        gp.sendall(
            (
                f"\\login\\\\challenge\\client\\authtoken\\{token}\\partnerid\\11"
                f"\\response\\{proof('client', server)}\\port\\0\\productid\\33\\gamename\\gmtest"
                "\\namespaceid\\16\\sdkrevision\\16\\id\\1\\final\\"
            ).encode()
        )
        reply = read_gp(gp, b"\\lc\\2\\")
        assert "\\rar\\namespaceid\\16\\partnerid\\11\\final\\" in reply
        assert "\\proof\\" + proof(server, "client") in reply
    location = account("svcloc", svc="9000", devtime="260102123456", **fields)
    assert location["returncd"] == "007" and location["svchost"] == "127.0.0.1:8091"
    work = Path(os.environ["CI_WORK"])
    backend = (work / "backend.log").read_bytes()
    assert all(value.encode() not in backend for value in (token, challenge, password))
    # Verify the disposable login survives the frontend JSON log round trip.
    with (work / "frontend.log").open(encoding="utf-8") as log:
        uploads = (
            json.loads(line.split("] POST ", 1)[1])
            for line in log
            if re.search(r"\[dwc\] +\[nas\] .*\[upload\] *:", line)
            and "] POST " in line
        )
        assert any(
            item["data"]["fields"] == {"action": "login", **fields} for item in uploads
        )
    return location["token"]


def publish(port: int, endpoint: str, key: str, **data):
    auth = "Bearer " + runtime_options[f"UNISPY_{key}_INTERNAL_TOKEN"]
    call(port, endpoint, "POST", 204, headers={"Authorization": auth}, json=data)


def downloads(token: str):
    encoded = base64.b64encode(PAYLOAD).decode()
    publish(
        8091,
        "/internal/dls1/policies",
        "DLS1",
        gamecd="RMCP",
        selection_mode="token_date_single",
        force_single_count=True,
    )
    for name in ("1.dat", "2.dat"):
        publish(
            8091,
            "/internal/dls1/content",
            "DLS1",
            gamecd="RMCP",
            filename=name,
            description="test",
            attrs=["", "", ""],
            body_base64=encoded,
        )
    fields = {"gamecd": "RMCP", "action": "list", "token": token}
    listing = call(8091, "/download", "POST", data=fields)
    assert listing.content.startswith(b"2.dat\t") and b"1.dat" not in listing.content
    fields.update(action="contents", contents="2.dat")
    assert call(8091, "/download", "POST", data=fields).content == PAYLOAD
    publish(
        8098,
        "/internal/wapp/assets",
        "WAPP",
        path="/announce/ci.bin",
        body_base64=encoded,
    )
    asset = call(8098, "/announce/ci.bin")
    assert asset.content == PAYLOAD
    assert call(8098, "/announce/ci.bin", "HEAD").headers["Content-Length"] == "256"
    call(
        8098,
        "/announce/ci.bin",
        expected=304,
        headers={"If-None-Match": asset.headers["ETag"]},
    )
    user = call(
        8097, "/cgi-bin/account.cgi", "POST", data={"mlid": "w1234567890123456"}
    )
    assert b"mlchkid=" in user.content
    call(8086, "/RaceService/test.txt")
    region = call(
        8086,
        "/RaceService/NintendoRacingService.asmx",
        "POST",
        headers={"SOAPAction": '"http://gamespy.net/RaceService/GetRegionalData"'},
        data=b"<Envelope><Body><GetRegionalData><gameid>1687</gameid></GetRegionalData></Body></Envelope>",
    )
    assert b"<regionname>Worldwide</regionname>" in region.content


def pokemon():
    for port, path in (
        (18087, "/testdwc/web/client/get2.asp"),
        (18087, "/syachi2ds/web/worldexchange/info.asp"),
        (18087, "/pokemondpds/web/enc/lobby/getSchedule.asp"),
        (8087, "/pokemondpds/worldexchange/info.asp"),
        (8092, "/pokemondpds/web/enc/lobby/getSchedule.asp"),
    ):
        token = call(port, path + "?pid=1395").content
        assert len(token) == 32 and token.isalnum()
    # A challenge acquired through GameStats2 is redeemable exactly once on GTS.
    gts_path = "/pokemondpds/worldexchange/info.asp?pid=0"
    challenge = call(18087, gts_path).content
    key = runtime_options["UNISPY_PKMN_GTS_GEN4_KEY"].encode()
    proof = hashlib.sha1(key + challenge).hexdigest()
    path = f"{gts_path}&hash={proof}&data=SjssHQAEQs4%3D"
    assert call(8087, path).content == bytes([1, 0])
    assert call(18087, path).content.startswith(b"error: token not found")
    call(
        18087,
        "/testdwc/web/admin/getcsv.asp",
        expected=403,
        headers={"X-Forwarded-For": "192.0.2.8"},
    )
    call(8089, "/dsio/gw", expected=401)
    assert call(8088, "/pokemon/validate", "POST", data=b"ci\0\0\0").content == bytes(
        129
    )
    with socket.create_connection((HOST, 12400), timeout=5) as client:
        client.sendall(struct.pack("<I", 7821))
        assert client.recv(1) == b""
    with socket.create_connection((HOST, 12401), timeout=5) as client:
        packet = struct.pack("<IBB2xI", 0x370, 8, 90, 123).ljust(0x370, b"\0")
        for chunk in (packet[:2], packet[2:5], packet[5:]):
            client.sendall(chunk)
        result = struct.unpack("<IBBHQ", client.makefile("rb").read(16))
        assert result[:4] == (16, 8, 90, 0) and result[4] > 0


if __name__ == "__main__":
    assert os.environ["MODE"] == "direct" and os.environ["PGDATABASE"] == "unispy_ci"
    registry = requests.post(
        "http://127.0.0.1:8080/services",
        json={
            "info": {
                "server_id": "00000000-0000-4000-8000-000000000001",
                "client_ip": "127.0.0.1",
                "client_port": 8080,
            },
            "data": {"protocol": "dwc", "online": True},
        },
        timeout=5,
    ).json()
    assert {row["server_name"] for row in registry} == set(ServiceName)
    service_token = login()
    downloads(service_token)
    pokemon()
    print(
        "PASS DWC registration, NAS to GP, downloads, rankings, Wii and Pokémon sockets"
    )
