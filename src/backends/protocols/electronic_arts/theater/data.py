"""Connection-owned Theater games, players and leases."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.protocols.electronic_arts import (
    EaTheaterGames,
    EaTheaterPlayers,
)


def _validate(fields: dict[str, str]) -> None:
    if (
        len(fields) > 128
        or sum(len(k.encode()) + len(v.encode()) + 2 for k, v in fields.items()) > 8192
    ):
        raise ValueError("Theater field limit exceeded")


def _serialize(fields: dict[str, str]) -> str:
    _validate(fields)
    return json.dumps(fields)


@dataclass
class Game:
    gid: int
    owner: str
    fields: dict[str, str]


class Store:
    def __init__(self, db: Session, owner: str, timeout: int):
        self.db = db
        self.owner = owner
        self.expiry = datetime.now(UTC) + timedelta(seconds=timeout)

    def close(self) -> None:
        self.db.execute(
            sa.delete(EaTheaterGames)
            .where(EaTheaterGames.owner == sa.bindparam("owner"))
            .execution_options(synchronize_session=False),
            {"owner": self.owner},
        )
        self.db.execute(
            sa.delete(EaTheaterPlayers)
            .where(EaTheaterPlayers.owner == sa.bindparam("owner"))
            .execution_options(synchronize_session=False),
            {"owner": self.owner},
        )

    def renew(self) -> None:
        params = {"owner": self.owner, "expiry": self.expiry}
        self.db.execute(
            sa.update(EaTheaterGames)
            .values({"expires_at": params["expiry"]})
            .where(
                sa.and_(
                    (EaTheaterGames.owner == params["owner"]),
                    (EaTheaterGames.expires_at > sa.func.now()),
                )
            )
            .execution_options(synchronize_session=False)
        )
        self.db.execute(
            sa.update(EaTheaterPlayers)
            .values({"expires_at": params["expiry"]})
            .where(
                sa.and_(
                    (EaTheaterPlayers.owner == params["owner"]),
                    (EaTheaterPlayers.expires_at > sa.func.now()),
                )
            )
            .execution_options(synchronize_session=False)
        )

    def admission(self) -> None:
        # Take this before per-game row locks. Bound the work done for each request.
        self.db.execute(
            sa.select(sa.func.pg_advisory_xact_lock(sa.literal(646513982105)))
        )
        theater_games_alias = aliased(EaTheaterGames, name="theater_games")
        self.db.execute(
            sa.delete(EaTheaterGames)
            .where(
                EaTheaterGames.id.in_(
                    sa.select(theater_games_alias.id)
                    .select_from(theater_games_alias)
                    .where(theater_games_alias.expires_at <= sa.func.now())
                    .limit(sa.literal(64))
                    .with_for_update(skip_locked=True)
                )
            )
            .execution_options(synchronize_session=False)
        )
        theater_players_alias = aliased(EaTheaterPlayers, name="theater_players")
        self.db.execute(
            sa.delete(EaTheaterPlayers)
            .where(
                sa.tuple_(EaTheaterPlayers.game_id, EaTheaterPlayers.pid).in_(
                    sa.select(theater_players_alias.game_id, theater_players_alias.pid)
                    .select_from(theater_players_alias)
                    .where(theater_players_alias.expires_at <= sa.func.now())
                    .limit(sa.literal(256))
                    .with_for_update(skip_locked=True)
                )
            )
            .execution_options(synchronize_session=False)
        )

    def game(self, gid: str) -> Game:
        if (
            not gid.isascii()
            or not gid.isdecimal()
            or len(gid) > 19
            or int(gid) >= 2**63
        ):
            raise ValueError("Invalid game ID")
        row = self.db.execute(
            sa.select(EaTheaterGames.id, EaTheaterGames.owner, EaTheaterGames.fields)
            .select_from(EaTheaterGames)
            .where(
                sa.and_(
                    (EaTheaterGames.id == sa.bindparam("gid")),
                    (EaTheaterGames.expires_at > sa.func.now()),
                )
            )
            .with_for_update(),
            {"gid": int(gid)},
        ).first()
        if not row:
            raise ValueError("Unknown game")
        return Game(row.id, row.owner, row.fields)

    def create(self, fields: dict[str, str]) -> Game:
        self.admission()
        total, owned = self.db.execute(
            sa.select(
                sa.func.count(),
                sa.func.count().filter(EaTheaterGames.owner == sa.bindparam("owner")),
            )
            .select_from(EaTheaterGames)
            .where(EaTheaterGames.expires_at > sa.func.now()),
            {"owner": self.owner},
        ).one()
        if total >= 4096 or owned >= 16:
            raise ValueError("Game capacity reached")
        gid = self.db.execute(
            pg.insert(EaTheaterGames)
            .values(
                {
                    "owner": sa.bindparam("owner"),
                    "fields": sa.cast(
                        sa.type_coerce(sa.bindparam("fields"), sa.Text), pg.JSONB
                    ),
                    "expires_at": sa.bindparam("expiry"),
                }
            )
            .returning(EaTheaterGames.id)
            .execution_options(dml_strategy="orm"),
            {"owner": self.owner, "fields": _serialize(fields), "expiry": self.expiry},
        ).scalar_one()
        # GID is stored in its own column, but counts toward the wire limit.
        _validate({**fields, "GID": str(gid)})
        return Game(gid, self.owner, fields)

    def update(self, game: Game, updates: dict[str, str]) -> None:
        if game.owner != self.owner:
            raise ValueError("Not the game owner")
        game.fields.update(updates)
        _validate({**game.fields, "GID": str(game.gid)})
        self.db.execute(
            sa.update(EaTheaterGames)
            .values(
                {
                    "fields": sa.cast(
                        sa.type_coerce(sa.bindparam("p_fields"), sa.Text), pg.JSONB
                    ),
                    "expires_at": sa.bindparam("p_expiry"),
                }
            )
            .where(EaTheaterGames.id == sa.bindparam("p_gid"))
            .execution_options(synchronize_session=False),
            {
                f"p_{k}": v
                for k, v in {
                    "fields": json.dumps(game.fields),
                    "gid": game.gid,
                    "expiry": self.expiry,
                }.items()
            },
        )

    def player(
        self, game: Game, pid: str, command: str, updates: dict[str, str]
    ) -> None:
        if not pid.strip() or len(pid.encode()) > 256:
            raise ValueError("Invalid player ID")
        key = {"gid": game.gid, "pid": pid}
        previous = self.db.execute(
            sa.select(EaTheaterPlayers.owner, EaTheaterPlayers.fields)
            .select_from(EaTheaterPlayers)
            .where(
                sa.and_(
                    (EaTheaterPlayers.game_id == sa.bindparam("gid")),
                    (EaTheaterPlayers.pid == sa.bindparam("pid")),
                    (EaTheaterPlayers.expires_at > sa.func.now()),
                )
            )
            .with_for_update(),
            key,
        ).first()
        host = game.owner == self.owner
        if previous and previous.owner != self.owner and not host:
            raise ValueError("Not the player owner")
        if command == "PLVT":
            if not previous:
                raise ValueError("Unknown player")
            self.db.execute(
                sa.delete(EaTheaterPlayers)
                .where(
                    sa.and_(
                        (EaTheaterPlayers.game_id == sa.bindparam("gid")),
                        (EaTheaterPlayers.pid == sa.bindparam("pid")),
                    )
                )
                .execution_options(synchronize_session=False),
                key,
            )
            return
        if previous is None:
            if command != "EGAM" and not host:
                raise ValueError("Join required")
            total, hosted, owned = self.db.execute(
                sa.select(
                    sa.func.count(),
                    sa.func.count().filter(
                        EaTheaterPlayers.game_id == sa.bindparam("gid")
                    ),
                    sa.func.count().filter(
                        EaTheaterPlayers.owner == sa.bindparam("owner")
                    ),
                )
                .select_from(EaTheaterPlayers)
                .where(EaTheaterPlayers.expires_at > sa.func.now()),
                {"gid": game.gid, "owner": self.owner},
            ).one()
            if total >= 65536 or hosted >= 256 or owned >= 16:
                raise ValueError("Player capacity reached")
        fields = previous.fields if previous else {}
        if previous and previous.owner != self.owner:
            # Host-side PENT/UPLA must not replace the player's observed endpoint.
            updates.pop("IP", None)
            updates.pop("PORT", None)
        fields.update(updates)
        incoming = pg.insert(EaTheaterPlayers).values(
            {
                "game_id": sa.bindparam("gid"),
                "pid": sa.bindparam("pid"),
                "owner": sa.bindparam("owner"),
                "fields": sa.cast(
                    sa.type_coerce(sa.bindparam("fields"), sa.Text), pg.JSONB
                ),
                "expires_at": sa.bindparam("expiry"),
            }
        )
        self.db.execute(
            incoming.on_conflict_do_update(
                index_elements=["game_id", "pid"],
                set_={
                    "owner": incoming.excluded.owner,
                    "fields": incoming.excluded.fields,
                    "expires_at": incoming.excluded.expires_at,
                },
            ).execution_options(dml_strategy="orm"),
            {
                **key,
                "owner": previous.owner if previous else self.owner,
                "fields": _serialize(fields),
                "expiry": self.expiry,
            },
        )
