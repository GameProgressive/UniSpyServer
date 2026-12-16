"""The public QR browser deliberately publishes no raw key/value maps."""

import re

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.protocols.public_api import (
    PublicApiGames,
    PublicApiServers,
)


def games(db: Session, slug: str | None):
    c_ref = (
        sa.select(PublicApiServers.slug, sa.func.count().label("servers"))
        .select_from(PublicApiServers)
        .group_by(PublicApiServers.slug)
        .subquery("c")
    )
    rows = db.execute(
        sa.select(
            PublicApiGames.game_id,
            PublicApiGames.slug,
            PublicApiGames.game_name,
            PublicApiGames.title,
            PublicApiGames.release_year,
            PublicApiGames.genre,
            PublicApiGames.studio,
            PublicApiGames.description,
            PublicApiGames.cover_url,
            PublicApiGames.platforms,
            PublicApiGames.aliases,
            PublicApiGames.services,
            PublicApiGames.featured,
            PublicApiGames.created_at,
            PublicApiGames.updated_at,
            sa.func.coalesce(c_ref.c.servers, sa.literal(0)).label("servers"),
        )
        .select_from(
            sa.join(
                PublicApiGames, c_ref, PublicApiGames.slug == c_ref.c.slug, isouter=True
            )
        )
        .where(
            sa.or_(
                sa.cast(sa.bindparam("slug"), sa.Text).is_(None),
                (PublicApiGames.slug == sa.bindparam("slug")),
            )
        )
        .order_by(PublicApiGames.title, PublicApiGames.slug),
        {"slug": slug},
    )
    return [
        {
            "slug": r.slug,
            "name": r.title,
            "sortName": r.title,
            "releaseYear": r.release_year,
            "genre": r.genre or "",
            "studio": r.studio or "",
            "description": r.description or "",
            "status": "active",
            "platforms": r.platforms or [],
            "services": r.services if r.services is not None else ["GameSpy"],
            "aliases": r.aliases or [],
            "gamespyGamenames": [r.game_name],
            "featured": bool(r.featured),
            "coverUrl": r.cover_url,
            "createdAt": r.created_at,
            "updatedAt": r.updated_at,
            "liveServerCount": r.servers,
        }
        for r in rows
    ]


def _table(data: dict[str, str], name: str, columns: tuple[str, ...]):
    rows = []
    for i in range(256):
        if label := data.get(name + str(i)):
            rows.append(
                {
                    "name": label,
                    "values": {
                        k: data[k + str(i)] for k in columns if k + str(i) in data
                    },
                }
            )
    return {
        "columns": [k for k in columns if any(k in row["values"] for row in rows)],
        "rows": rows,
    }


def servers(db: Session, key: str | None):
    if key is not None and (
        not key.isascii() or not key.isdecimal() or int(key) > 2147483647
    ):
        return []
    rows = db.execute(
        sa.select(
            PublicApiServers.id,
            PublicApiServers.game_name,
            PublicApiServers.slug,
            PublicApiServers.title,
            PublicApiServers.data,
        )
        .select_from(PublicApiServers)
        .where(
            sa.or_(
                sa.cast(sa.bindparam("id"), sa.Integer).is_(None),
                (PublicApiServers.id == sa.bindparam("id")),
            )
        )
        .order_by(PublicApiServers.id)
        .limit(sa.literal(10000)),
        {"id": int(key) if key else None},
    )
    result = []
    for r in rows:
        if not isinstance(r.data, dict):
            continue
        data = {
            k.lower(): str(v)[:256]
            for k, v in r.data.items()
            if isinstance(v, (str, int, float))
        }

        def number(field, values=data):
            raw = values.get(field, "")
            return int(raw) if re.fullmatch("[0-9]{1,6}", raw) else None

        server = {
            "id": str(r.id),
            "name": data.get("hostname") or r.game_name,
            "gamename": r.game_name,
            "gameName": r.title,
            "gameSlug": r.slug,
            "map": data.get("mapname"),
            "mode": data.get("gametype"),
            "players": number("numplayers"),
            "maxPlayers": number("maxplayers"),
            "country": data.get("country")
            if re.fullmatch("[a-zA-Z]{2}", data.get("country", ""))
            else None,
            "locked": data.get("password", "0").lower() not in ("0", "false", "no", ""),
        }
        if key:
            server.update(
                settings=[
                    {"key": k, "label": label, "value": data[k]}
                    for k, label in (
                        ("gamever", "Version"),
                        ("gamemode", "Mode"),
                        ("timelimit", "Time limit"),
                        ("fraglimit", "Frag limit"),
                        ("friendlyfire", "Friendly fire"),
                        ("dedicated", "Dedicated"),
                    )
                    if k in data
                ],
                playerList=_table(
                    data, "player_", ("score_", "ping_", "team_", "kills_", "deaths_")
                ),
                teamList=_table(data, "team_t", ("score_t",)),
            )
        result.append(server)
    return result
