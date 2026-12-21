"""Transactional database upgrades. Run with python -m backends.library.database.migrate."""

import argparse
import json
import time
from pathlib import Path

import psycopg
import sqlalchemy as sa
from psycopg import sql as pgsql
from psycopg.pq import TransactionStatus

from core.version import VERSION

from .baseline import catalog, recognize
from .migration_files import (
    HISTORY_VERSION,
    ROOT,
    Migration,
    MigrationError,
    expand,
    migrations,
    transaction_body,
)
from .migration_models import SchemaMigration, execute

LOCK = 0x554E49535059
DDL = """
CREATE SCHEMA IF NOT EXISTS common AUTHORIZATION unispy;
CREATE TABLE common.schema_migrations (
    version integer PRIMARY KEY CHECK (version > 0),
    name text NOT NULL,
    checksum varchar(64) NOT NULL,
    app_version text,
    applied_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    execution_ms bigint NOT NULL,
    baseline boolean NOT NULL
)
"""


def history(conn: psycopg.Connection, files: list[Migration]) -> int | None:
    relation = execute(
        conn, sa.select(sa.func.to_regclass("common.schema_migrations"))
    ).fetchone()
    if not relation or relation[0] is None:
        return None
    rows = execute(
        conn,
        sa.select(
            SchemaMigration.version, SchemaMigration.name, SchemaMigration.checksum
        ).order_by(SchemaMigration.version),
    ).fetchall()
    if not rows:
        raise MigrationError(
            "Empty version history; inspect the database before proceeding"
        )
    for index, (version, name, checksum) in enumerate(rows, 1):
        if version > len(files):
            raise MigrationError(
                f"Database version {version} is newer than this release"
            )
        if version != index:
            raise MigrationError(f"Missing database migration {index}")
        file = files[index - 1]
        if (name, checksum) != (file.name, file.checksum):
            raise MigrationError(
                f"History or checksum mismatch at {version}: {file.name}"
            )
    return len(rows)


def execute_script(conn: psycopg.Connection, script: str) -> None:
    # PostgreSQL SPI rejects embedded transaction control even if hidden
    # behind comments. Only the outer psycopg transaction may commit.
    block = (
        pgsql.SQL("BEGIN EXECUTE {}; END").format(pgsql.Literal(script)).as_string(conn)
    )
    conn.execute(pgsql.SQL("DO {}").format(pgsql.Literal(block)))
    conn.execute("SET LOCAL search_path=pg_catalog,public")


def verify_baseline(conn: psycopg.Connection, root: Path, version: int) -> None:
    tables = catalog(conn)
    tables.pop("common.schema_migrations", None)
    if recognize(root, tables) != (set(range(1, version + 1)), []):
        raise MigrationError("Database does not match the recorded schema")


def run(
    conn: psycopg.Connection,
    root: Path = ROOT,
    *,
    dry_run: bool = False,
    check: bool = False,
    app_version: str | None = None,
) -> list[str]:
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise MigrationError("Migration requires an idle dedicated connection")
    files = migrations(root)
    plan: list[str] = []
    with conn.transaction():
        if dry_run or check:
            conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL lock_timeout='30s'")
        execute(conn, sa.select(sa.func.pg_advisory_xact_lock(LOCK)))
        conn.execute("SET LOCAL search_path=pg_catalog,public")
        version = history(conn, files)
        if check and version != len(files):
            raise MigrationError(
                f"Expected version {len(files)}, found {version or 'unversioned'}"
            )
        if version in (10, HISTORY_VERSION):
            verify_baseline(conn, root, version)
        if version == len(files):
            return [f"Database current at version {version}"]
        adopted: set[int] = set()
        repairs: list[str] = []
        if not version:
            adopted, repairs = recognize(root, catalog(conn))
        for repair in repairs:
            plan.append(f"Repair {repair}")
            sql = transaction_body(expand(root, root / "migrations" / f"{repair}.sql"))
            if not dry_run:
                execute_script(conn, sql)
        if not version and not dry_run:
            if repairs:
                adopted, remaining = recognize(root, catalog(conn))
                if remaining:
                    raise MigrationError(
                        "Legacy upgrade did not produce a recognized schema"
                    )
            conn.execute(DDL)
        for file in files[version or 0 :]:
            baseline = file.version in adopted
            action = "Baseline" if baseline else "Apply"
            plan.append(f"{action} {file.version:04} {file.name}")
            if dry_run:
                continue
            start = time.monotonic_ns()
            if not baseline:
                execute_script(conn, file.sql)
            execute(
                conn,
                sa.insert(SchemaMigration).values(
                    version=file.version,
                    name=file.name,
                    checksum=file.checksum,
                    app_version=app_version or VERSION,
                    execution_ms=(time.monotonic_ns() - start) // 1_000_000,
                    baseline=baseline,
                ),
            )
            if file.version == HISTORY_VERSION:
                verify_baseline(conn, root, file.version)
    return plan


def connect(libpq: bool, config_dir: Path = ROOT / "config") -> psycopg.Connection:
    if libpq:
        return psycopg.connect(connect_timeout=5)
    config = json.loads((config_dir / "backend.json").read_text())["postgresql"]
    return psycopg.connect(
        host=config["server"],
        port=config["port"],
        user=config["username"],
        password=config["password"],
        dbname=config["database"],
        sslmode=config["ssl_mode"],
        connect_timeout=5,
    )


def ensure_database() -> None:
    """Also support running the backend directly without Compose."""
    from core import CONFIG_DIR

    with connect(False, CONFIG_DIR) as conn:
        run(conn)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["upgrade", "status", "check"], default="upgrade", nargs="?"
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--libpq",
        action="store_true",
        help="Use libpq connection settings instead of backend.json",
    )
    parser.add_argument("--app-version")
    args = parser.parse_args()
    try:
        with connect(args.libpq) as conn:
            if args.command == "status" or args.dry_run:
                files = migrations()
                with conn.transaction():
                    conn.execute("SET TRANSACTION READ ONLY")
                    current = history(conn, files)
                print(f"Current: {current or 'unversioned'} | Target: {len(files)}")
            lines = run(
                conn,
                dry_run=args.dry_run or args.command == "status",
                check=args.command == "check",
                app_version=args.app_version,
            )
        print("\n".join(lines))
    except psycopg.Error as exc:
        # PostgreSQL DETAIL may contain credentials or rows.
        raise SystemExit(
            f"Database migration failed ({exc.sqlstate or type(exc).__name__}): {exc.diag.message_primary or 'connection failed'}"
        ) from None
    except (MigrationError, OSError, KeyError, ValueError) as exc:
        raise SystemExit(f"Database migration failed: {exc}") from None


if __name__ == "__main__":
    main()
