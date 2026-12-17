from core.contracts.gateway import Request
from frontends.activision.protocols.tony_hawk.contracts import wire

_FILE = b"\x00\xffNative data\r\n--boundary-prefix\r\n"

_HEADERS = {"content-type": "multipart/form-data; boundary=boundary", "host": wire.HOST}

_KINDS = {
    "cap": (
        "levels",
        {
            "width": b"58",
            "height": b"58",
            "num_pieces": b"100",
            "num_gaps": b"1",
            "num_goals": b"2",
            "theme": b"1",
            "tod_script": b"0x1234",
        },
        b"58x58:100:1:2:1:4660:",
    ),
    "cas": ("skaters", {"is_male": b"1"}, b"1:"),
    "cag": ("goals", {"num_goals": b"12"}, b"12:"),
    "cat": ("tricks", {"score": b"1200"}, b"1200:"),
}


def _fields(kind="cap"):
    return {
        "filetype": kind.encode(),
        "player": b"Ren\xe9",
        "uniqueid": b"test-client",
        "description": b"Created by the test client",
        "checksum": str(wire.checksum(_FILE)).encode(),
        **_KINDS[kind][1],
    }


def _request(kind="cap", duplicate=None, **updates):
    fields = {**_fields(kind), **updates}
    body = bytearray()
    for key, value in [*fields.items(), ("filetype", duplicate or kind.encode())]:
        body.extend(
            f'--boundary\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'.encode()
        )
        body.extend(value + b"\r\n")
    body.extend(
        b'--boundary\r\nContent-Disposition: form-data; name="filename"; filename="My Park"\r\nContent-Type: application/octet-stream\r\n\r\n'
    )
    body.extend(_FILE + b"\r\n--boundary--\r\n")
    return Request(method="POST", path=wire.UPLOAD, headers=_HEADERS, body=bytes(body))
