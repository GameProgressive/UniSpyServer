"""Universe catalog and SCE-RT variable-information records."""

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from core.contracts.gateway import Request
from core.contracts.sony_computer_entertainment.commands import Application
from core.settings import runtime_options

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
) -> dict | None:
    if data.malformed:
        return None

    app_id = ch.app_id
    rows = _universes(db, app_id)
    if not rows and app_id:
        app_id = 0
        rows = _universes(db, app_id)
    online = (
        world_status(db, app_id)["players_online"]
        if rows and data.include_online
        else 0
    )
    return dict(
        version=ch.version,
        online=online,
        universes=[
            dict(
                universe_id=row.universe_id,
                name=row.name,
                endpoint=row.endpoint,
                port=row.port,
                description=row.description,
                max_users=row.max_users,
                extended_info=row.extended_info,
                svo_url=row.svo_url,
            )
            for row in rows
        ],
        news=(
            [entry.body for entry in announcements(db, app_id)]
            if rows and data.include_news
            else []
        ),
    )
