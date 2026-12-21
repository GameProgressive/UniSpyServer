from struct import pack
from types import SimpleNamespace

from frontends.sony_computer_entertainment.library.medius.records import record
from frontends.sony_computer_entertainment.library.medius.text import fixed


def login(data, r):
    if r.status:
        return pack("<H21s3xi168x", 0x0801, data.message_id, r.status)
    addresses = b"".join(
        pack("<I16sH2x", {"MLS": 1, "NAT": 3}[kind], fixed(host, 16), port)
        for kind, host, port in r.endpoints
    )
    return (
        pack(
            "<H21s3xiiiii",
            0x0801,
            data.message_id,
            0,
            r.account_id,
            r.account_type,
            0,
            1,
        )
        + addresses
        + bytes(68)
        + fixed(r.session_key, 17)
        + fixed(r.access_key, 17)
        + bytes(2)
    )


def render(result, data, op):
    r = SimpleNamespace(**result.details)
    if "outcome" in result.details:
        from frontends.sony_computer_entertainment.library.medius.outcomes import STATUS

        r.status = STATUS[r.outcome]
    if op == "Login":
        body = login(data, r)
    elif op == "ServerVersion":
        body = pack("<H", 34561) + data.message_id + fixed(r.version, 56)
    elif op == "GetMyAddress":
        body = pack("<H", 7169) + data.message_id + fixed(r.ip, 20) + bytes(7)
    else:
        body = pack("<H21s3xi", data.code + 256, data.message_id, r.status)
        if op == "BeginSession":
            body += fixed(r.key, 17) + bytes(3)
        if op == "CreateAccount":
            body += pack("<i", r.account_id)
    result.records = [record(10, body)]
