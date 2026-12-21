from ipaddress import IPv4Address
from struct import pack
from types import SimpleNamespace

from frontends.sony_computer_entertainment.library.medius.fields import (
    address,
    net_info,
)
from frontends.sony_computer_entertainment.library.medius.records import record
from frontends.sony_computer_entertainment.library.medius.text import fixed


def render(result, data, op):
    r = SimpleNamespace(**result.details)
    if "outcome" in result.details:
        from frontends.sony_computer_entertainment.library.medius.outcomes import STATUS

        r.status = STATUS[r.outcome]
    if op == "AddressProbe":
        result.body = IPv4Address(r.ip).packed + pack(">H", r.port)
    elif op == "BindAddress":
        result.records = [
            record(
                25,
                pack(
                    "<BBBHH4sH",
                    1,
                    8,
                    16,
                    r.slot,
                    r.count,
                    IPv4Address(r.ip).packed,
                    r.port,
                ),
            )
        ]
    elif op in ("AdmitServer", "AdmitPlayer"):
        result.records = [
            record(7, pack("<BBBHH", 1, 8, 16, r.slot, r.count) + fixed(r.ip, 16)),
            (
                record(24, address("DME_UDP", 10079))
                if r.player
                else record(26, pack("<H", r.count))
            ),
        ]
    elif op in ("StartGame", "BeginGameSession"):
        code = 0x0403 if op == "StartGame" else 0x0203
        body = (
            pack("<i158x", r.status)
            if r.status
            else bytes(6) + net_info("DME", 0, r.session, r.access)
        )
        result.records = [record(10, pack("<H", code) + data.message_id + body)]
    elif "version" in result.details:
        result.records = [
            record(26, pack("<H", r.count)),
            record(10, bytes(2) + fixed(r.version, 16)),
        ]
    else:
        result.records = [
            record(38, pack("<BI", 4, 0)),
            record(24, address("DME_UDP", 10079)),
        ]
