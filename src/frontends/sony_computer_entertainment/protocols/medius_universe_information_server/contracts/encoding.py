from struct import pack
from types import SimpleNamespace

from frontends.sony_computer_entertainment.library.medius.records import record
from frontends.sony_computer_entertainment.library.medius.text import fixed


def render(result, data, op):
    r = SimpleNamespace(**result.details)
    mid = data.message_id
    mask = data.mask
    rows = [SimpleNamespace(**x) for x in r.universes]
    online = r.online
    messages: list[bytes] = []
    for i, row in enumerate(rows or [None]):
        if row and mask & 512:
            url = row.svo_url.encode()[:254]
            field = (
                bytes([len(url) + 1]) + url
                if r.version >= 109
                else fixed(row.svo_url, 128)
            )
            messages.append(pack("<H21x", 0x1E04) + field)
        msg = pack("<H21siI", 0x1104, mid, int(row is None), mask)
        if mask & 4:
            msg += pack("<i", row.universe_id if row else 0)
        if mask & 8:
            msg += fixed(row.name if row else "", 128)
        if mask & 16:
            msg += fixed(row.endpoint if row else "", 128) + pack(
                "<i", row.port if row else 0
            )
        if mask & 32:
            msg += fixed(row.description if row else "", 256)
        if mask & 64:
            msg += pack("<iii", 1, online, row.max_users) if row else bytes(12)
        if mask & 128:
            msg += bytes(136)
        if mask & 256:
            msg += fixed(row.extended_info if row else "", 128)
        messages.append(msg + pack("<B3x", i + 1 >= len(rows)))
    if rows and mask & 2:
        news = [SimpleNamespace(body=v) for v in r.news]
        for i, entry in enumerate(news or [None]):
            msg = pack("<H21s3xi", 0xC901, mid, int(entry is None))
            messages.append(
                msg
                + fixed(entry.body if entry else "", 256)
                + pack("<B3x", i + 1 >= len(news))
            )
    result.records = [record(10, item) for item in messages]
