"""Recognize unversioned installations, including independently installed services."""

import json
from pathlib import Path

import psycopg
import sqlalchemy as sa

from .migration_files import MigrationError
from .migration_models import Attribute, Constraint, Namespace, Relation, execute

MOVED = (
    "gamespy.chat_channel_caches",
    "gamespy.chat_user_caches",
    "gamespy.chat_channel_user_caches",
    "gamespy.arcade_chatclubs",
    "sce.mls_channels",
    "sce.mls_channel_players",
)


def catalog(conn: psycopg.Connection) -> dict[str, str]:
    query = (
        sa.select(
            Namespace.nspname,
            Relation.relname,
            Attribute.attname,
            sa.func.format_type(Attribute.atttypid, Attribute.atttypmod),
            Attribute.attnotnull,
            sa.func.array_position(Constraint.conkey, Attribute.attnum),
        )
        .select_from(Relation)
        .join(Namespace, Namespace.oid == Relation.relnamespace)
        .join(Attribute, Attribute.attrelid == Relation.oid)
        .outerjoin(
            Constraint,
            sa.and_(Constraint.conrelid == Relation.oid, Constraint.contype == "p"),
        )
        .where(
            Relation.relkind.in_(("r", "p", "v")),
            ~Namespace.nspname.like("pg_%"),
            Namespace.nspname != "information_schema",
            Attribute.attnum > 0,
            ~Attribute.attisdropped,
        )
        .order_by(Attribute.attname.collate("C"))
    )
    columns: dict[str, list[str]] = {}
    for schema, table, name, kind, required, position in execute(conn, query):
        suffix = "!" if required else ""
        if position is not None:
            suffix += f"#{position}"
        columns.setdefault(f"{schema}.{table}", []).append(f"{name}:{kind}{suffix}")
    return {table: ",".join(fields) for table, fields in columns.items()}


def recognize(root: Path, tables: dict[str, str]) -> tuple[set[int], list[str]]:
    """Return complete groups and any known historical repairs. Never infer a prefix from the last table."""
    groups = json.loads((root / "migrations/legacy.json").read_text())
    found: set[int] = set()
    repairs: list[str] = []
    if not tables:
        return found, repairs
    actual = tables.copy()
    legacy = "unispy.games" in actual
    split = "gamespy.games" in actual
    if legacy == split:
        raise MigrationError(
            "Unrecognized or ambiguous installation: expected exactly one GameSpy schema"
        )
    if legacy:
        if any(k.startswith(("gamespy.", "common.")) for k in actual):
            raise MigrationError("Incomplete legacy schema split")
        if "gameid:" in actual["unispy.games"]:
            if "from_user:" not in actual.get(
                "unispy.messages", ""
            ) or "emailverified:" not in actual.get("unispy.users", ""):
                raise MigrationError(
                    "Unknown P0 identity layout. Review message identity mapping before upgrade"
                )
            return {1}, ["schema_p1"]
        if "unispy.game_status_snapshot" not in actual:
            repairs.append("gamestats_snapshots")
            actual["unispy.game_status_snapshot"] = groups["1"][
                "unispy.game_status_snapshot"
            ]
    else:
        if "common.frontend_info" not in actual:
            raise MigrationError("Missing common.frontend_info")
        # Before partner support, the split schema had no instance_id and
        # optionally included the complete nine-table GameSpy service group.
        if "instance_id:" not in actual["common.frontend_info"]:
            if any(
                k.startswith(("common.partner_", "gamespy.partner_")) for k in actual
            ):
                raise MigrationError("Incomplete partner registry")
            groups["2"] = {}
        if (
            "activision.th_assets" in actual
            and "thug2_plain:" not in actual["activision.th_assets"]
        ):
            repairs.append("th_asset_encoding")
            actual["activision.th_assets"] += ",thug2_plain:boolean!"
        if any("common." + k.split(".")[1] in actual for k in MOVED):
            for key in MOVED:
                destination = "common." + key.split(".")[1]
                if key in actual or destination not in actual:
                    raise MigrationError(f"Conflicting or missing chat table: {key}")
                actual[key] = actual.pop(destination)
            if not {"common.chat_channels", "common.chat_members"} <= actual.keys():
                raise MigrationError("Missing shared chat views")
            found.add(9)
        groups["1"] = {
            k.replace("unispy.", "gamespy."): v
            for k, v in groups["1"].items()
            if k != "unispy.frontend_info"
        }
    if 9 in found and "channel_modes:" in actual["gamespy.chat_channel_caches"]:
        expected_chat = groups["1"]
        for table in MOVED[:3]:
            columns = expected_chat[table].split(",")
            renamed: dict[str, str] = {
                "nick_name": "display_name",
                "modes": "channel_modes",
                "invited_nicks": "invitations",
                "banned_nicks": "ban_rules",
            }
            expected_chat[table] = ",".join(
                f"{renamed.get(key, key)}:{spec}"
                for column in columns
                for key, spec in [column.split(":", 1)]
                if key
                not in {"is_channel_creator", "is_channel_operator", "is_voiceable"}
            )
        expected_chat["gamespy.chat_channel_user_caches"] += (
            ",role:character varying!,member_modes:jsonb!"
        )
        found.add(10)
    if 10 in found and "cd_key:text" in actual.get("gamespy.gcd_keys", "").split(","):
        # The v11 import format retains historical keys but permits hash-only rows.
        for number, table, before, after in (
            ("2", "gamespy.gcd_keys", "cd_key:text!", "cd_key:text"),
            ("6", "gamespy.arcade_service_files", "md5:text,", "md5:text!,"),
        ):
            groups[number][table] = groups[number][table].replace(before, after)
        found.add(11)
    for number, expected in groups.items():
        version = int(number)
        if version != 1 and not actual.keys() & expected.keys():
            continue
        for table, fields in expected.items():
            if table not in actual:
                raise MigrationError(f"Incomplete migration {number}: missing {table}")
            if sorted(fields.split(",")) != sorted(actual[table].split(",")):
                raise MigrationError(
                    f"Unexpected columns, types, nullability or primary key in {table}"
                )
        found.add(version)
    return found, repairs
