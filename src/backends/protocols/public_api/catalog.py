"""The public QR browser deliberately publishes no raw key/value maps."""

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
        server = {
            k: r.data.get(k)
            for k in (
                "name",
                "map",
                "mode",
                "players",
                "maxPlayers",
                "country",
                "locked",
            )
        }
        server.update(
            id=str(r.id), gamename=r.game_name, gameName=r.title, gameSlug=r.slug
        )
        if key:
            server.update(
                {k: r.data.get(k) for k in ("settings", "playerList", "teamList")}
            )
        result.append(server)
    return result
