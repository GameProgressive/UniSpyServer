"""Connection-owned Theater games, players and leases."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session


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
            text("DELETE FROM ea.theater_games WHERE owner=:owner"),
            {"owner": self.owner},
        )
        self.db.execute(
            text("DELETE FROM ea.theater_players WHERE owner=:owner"),
            {"owner": self.owner},
        )

    def renew(self) -> None:
        params = {"owner": self.owner, "expiry": self.expiry}
        self.db.execute(
            text("""
            UPDATE ea.theater_games SET expires_at=:expiry WHERE owner=:owner AND expires_at>now()
        """),
            params,
        )
        self.db.execute(
            text("""
            UPDATE ea.theater_players SET expires_at=:expiry WHERE owner=:owner AND expires_at>now()
        """),
            params,
        )

    def admission(self) -> None:
        # Take this before per-game row locks. Bound the work done for each request.
        self.db.execute(text("SELECT pg_advisory_xact_lock(646513982105)"))
        self.db.execute(
            text("""
            DELETE FROM ea.theater_games WHERE id IN
              (SELECT id FROM ea.theater_games WHERE expires_at<=now() LIMIT 64 FOR UPDATE SKIP LOCKED)
        """)
        )
        self.db.execute(
            text("""
            DELETE FROM ea.theater_players WHERE (game_id,pid) IN
              (SELECT game_id,pid FROM ea.theater_players WHERE expires_at<=now() LIMIT 256 FOR UPDATE SKIP LOCKED)
        """)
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
            text("""
            SELECT id,owner,fields FROM ea.theater_games WHERE id=:gid AND expires_at>now() FOR UPDATE
        """),
            {"gid": int(gid)},
        ).first()
        if not row:
            raise ValueError("Unknown game")
        return Game(row.id, row.owner, row.fields)

    def create(self, fields: dict[str, str]) -> Game:
        self.admission()
        total, owned = self.db.execute(
            text("""
            SELECT count(*), count(*) FILTER (WHERE owner=:owner)
            FROM ea.theater_games WHERE expires_at>now()
        """),
            {"owner": self.owner},
        ).one()
        if total >= 4096 or owned >= 16:
            raise ValueError("Game capacity reached")
        gid = self.db.execute(
            text("""
            INSERT INTO ea.theater_games (owner,fields,expires_at)
            VALUES (:owner,CAST(:fields AS jsonb),:expiry) RETURNING id
        """),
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
            text("""
            UPDATE ea.theater_games SET fields=CAST(:fields AS jsonb),expires_at=:expiry WHERE id=:gid
        """),
            {"fields": json.dumps(game.fields), "gid": game.gid, "expiry": self.expiry},
        )

    def player(
        self, game: Game, pid: str, command: str, updates: dict[str, str]
    ) -> None:
        if not pid.strip() or len(pid.encode()) > 256:
            raise ValueError("Invalid player ID")
        key = {"gid": game.gid, "pid": pid}
        previous = self.db.execute(
            text("""
            SELECT owner,fields FROM ea.theater_players
            WHERE game_id=:gid AND pid=:pid AND expires_at>now() FOR UPDATE
        """),
            key,
        ).first()
        host = game.owner == self.owner
        if previous and previous.owner != self.owner and not host:
            raise ValueError("Not the player owner")
        if command == "PLVT":
            if not previous:
                raise ValueError("Unknown player")
            self.db.execute(
                text("DELETE FROM ea.theater_players WHERE game_id=:gid AND pid=:pid"),
                key,
            )
            return
        if previous is None:
            if command != "EGAM" and not host:
                raise ValueError("Join required")
            total, hosted, owned = self.db.execute(
                text("""
                SELECT count(*),count(*) FILTER (WHERE game_id=:gid),count(*) FILTER (WHERE owner=:owner)
                FROM ea.theater_players WHERE expires_at>now()
            """),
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
        self.db.execute(
            text("""
            INSERT INTO ea.theater_players (game_id,pid,owner,fields,expires_at)
            VALUES (:gid,:pid,:owner,CAST(:fields AS jsonb),:expiry)
            ON CONFLICT (game_id,pid) DO UPDATE SET
            owner=excluded.owner,fields=excluded.fields,expires_at=excluded.expires_at
        """),
            {
                **key,
                "owner": previous.owner if previous else self.owner,
                "fields": _serialize(fields),
                "expiry": self.expiry,
            },
        )
