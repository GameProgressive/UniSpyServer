"""Universe catalog and SCE-RT variable-information records."""

from core.settings import runtime_options
from struct import pack

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from core.contracts.gateway import Request
from core.contracts.sony_computer_entertainment.commands import Application
from core.contracts.sony_computer_entertainment.medius import fixed

from . import data as storage

TITLES = {
    0: "UniSpy Default Universe",
    10684: "Ratchet & Clank: Up Your Arsenal (NTSC)",
    10724: "Killzone (NTSC)",
    10444: "Killzone (PAL)",
}


def world_status(db: Session, app_id: int) -> dict[str, int]:
    lobby = storage.select_mls_game_worlds(db, {"app": app_id}).one()
    dme = storage.select_dme_clients(db, {"app": app_id}).one()
    return {
        "app_id": app_id,
        "active_lobby_worlds": lobby[0],
        "lobby_players": lobby[1],
        "active_dme_worlds": dme[0],
        "dme_players": dme[1],
        "players_online": lobby[1] + dme[1],
    }


def announcements(db: Session, app_id: int):
    return storage.select_muis_announcements(db, {"id": app_id}).all()


def _universes(db: Session, app_id: int):
    if app_id in TITLES:
        storage.insert_muis_universes(
            db,
            {
                "app": app_id,
                "name": TITLES[app_id],
                "description": "UniSpy " + TITLES[app_id],
                "host": runtime_options.get("UNISPY_MUIS_MUM_ADDRESS", "127.0.0.1"),
                "port": int(runtime_options.get("UNISPY_MUIS_MUM_PORT", "10075")),
                "url": runtime_options.get("UNISPY_MUIS_SVO_URL", ""),
                "max_users": int(runtime_options.get("UNISPY_MUIS_MAX_USERS", "10000")),
            },
        )
    return storage.select_muis_universes(db, {"app": app_id}).all()


def handle_app(
    db: Session, ch: Channel, request: Request, data: Application
) -> list[bytes]:
    if data.size < 38 or data.code != 51201:
        return []
    mid = data.message_id
    mask = data.mask
    app_id = ch.app_id
    rows = _universes(db, app_id)
    if not rows and app_id:
        app_id = 0
        rows = _universes(db, app_id)
    online = world_status(db, app_id)["players_online"] if rows and mask & 64 else 0
    messages: list[bytes] = []
    for i, row in enumerate(rows or [None]):
        if row and mask & 512:
            url = row.svo_url.encode()[:254]
            field = (
                bytes([len(url) + 1]) + url
                if ch.version >= 109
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
        news = announcements(db, app_id)
        for i, entry in enumerate(news or [None]):
            msg = pack("<H21s3xi", 0xC901, mid, int(entry is None))
            messages.append(
                msg
                + fixed(entry.body if entry else "", 256)
                + pack("<B3x", i + 1 >= len(news))
            )
    return messages
