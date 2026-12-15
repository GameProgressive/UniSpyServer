"""Universe catalog and SCE-RT variable-information records."""

import os
from struct import pack, unpack_from

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel
from core.contracts.gateway import Request
from core.contracts.sce.medius import fixed

TITLES = {
    0: "UniSpy Default Universe",
    10684: "Ratchet & Clank: Up Your Arsenal (NTSC)",
    10724: "Killzone (NTSC)",
    10444: "Killzone (PAL)",
}


def world_status(db: Session, app_id: int) -> dict[str, int]:
    lobby = db.execute(
        text("""SELECT count(*) FILTER(WHERE status=2),
           coalesce(sum(player_count) FILTER(WHERE status<>3),0)
           FROM sce.mls_game_worlds WHERE app_id=:app"""),
        {"app": app_id},
    ).one()
    dme = db.execute(
        text("""SELECT count(DISTINCT world_id),count(*) FROM sce.dme_clients
                      WHERE app_id=:app AND ready AND world_id IS NOT NULL"""),
        {"app": app_id},
    ).one()
    return {
        "app_id": app_id,
        "active_lobby_worlds": lobby[0],
        "lobby_players": lobby[1],
        "active_dme_worlds": dme[0],
        "dme_players": dme[1],
        "players_online": lobby[1] + dme[1],
    }


def announcements(db: Session, app_id: int):
    return db.execute(
        text("""SELECT announcement_id,app_id,body,created_at
           FROM sce.muis_announcements WHERE enabled AND app_id=:id ORDER BY announcement_id DESC"""),
        {"id": app_id},
    ).all()


def _universes(db: Session, app_id: int):
    if app_id in TITLES:
        db.execute(
            text("""INSERT INTO sce.muis_universes
             (app_id,name,description,endpoint,port,svo_url,max_users)
             SELECT :app,:name,:description,:host,:port,:url,:max_users
             WHERE NOT EXISTS (SELECT 1 FROM sce.muis_universes WHERE app_id=:app)
             ON CONFLICT DO NOTHING"""),
            {
                "app": app_id,
                "name": TITLES[app_id],
                "description": "UniSpy " + TITLES[app_id],
                "host": os.getenv("UNISPY_MUIS_MUM_ADDRESS", "127.0.0.1"),
                "port": int(os.getenv("UNISPY_MUIS_MUM_PORT", "10075")),
                "url": os.getenv("UNISPY_MUIS_SVO_URL", ""),
                "max_users": int(os.getenv("UNISPY_MUIS_MAX_USERS", "10000")),
            },
        )
    return db.execute(
        text("""SELECT * FROM sce.muis_universes
          WHERE app_id=:app AND enabled ORDER BY universe_rowid"""),
        {"app": app_id},
    ).all()


def handle_app(db: Session, ch: Channel, request: Request, data: bytes) -> list[bytes]:
    if len(data) < 38 or data[:2] != b"\x01\xc8":
        return []
    mid = data[2:23]
    mask = unpack_from("<I", data, 26)[0]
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
