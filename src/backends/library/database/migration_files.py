"""Load the ordered release SQL, resolving psql includes relative to their file."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4] / "common"
HISTORY_VERSION = 10


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str
    checksum: str


def expand(root: Path, file: Path, stack: tuple[Path, ...] = ()) -> str:
    file = file.resolve()
    if not file.is_relative_to((root / "migrations").resolve()) or file in stack:
        raise MigrationError(f"Unsafe or recursive include: {file.name}")
    sql = file.read_text(encoding="utf-8")
    lines = []
    for line in sql.splitlines():
        command = line.strip()
        if command.startswith("\\ir "):
            path = file.parent / command[4:].strip()
            lines.append(expand(root, path, (*stack, file)))
        elif command == "\\set ON_ERROR_STOP on":
            continue
        elif command.startswith("\\"):
            raise MigrationError(f"Unsupported psql command in {file.name}")
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def transaction_body(sql: str) -> str:
    # Only unwrap the legacy standalone transaction pair. Never allow a
    # script to commit separately from its history row.
    lines = sql.splitlines()
    active = [
        i
        for i, line in enumerate(lines)
        if line.strip() and not line.lstrip().startswith("--")
    ]
    if not active:
        raise MigrationError("Empty migration")
    if (
        lines[active[0]].strip().upper() == "BEGIN;"
        and lines[active[-1]].strip().upper() == "COMMIT;"
    ):
        lines[active[0]] = lines[active[-1]] = ""
    body = "\n".join(lines)
    if re.search(
        r"(?:^|;)\s*(?:COMMIT|ROLLBACK|ABORT|START\s+TRANSACTION|PREPARE\s+TRANSACTION|BEGIN\s*;)",
        body,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise MigrationError("Unexpected transaction control in migration")
    return body


def migrations(root: Path = ROOT) -> list[Migration]:
    result = []
    for path in sorted((root / "migrations/versions").glob("*.sql")):
        match = re.fullmatch(r"(\d{4})_([a-z][a-z0-9_]*)", path.stem)
        if not match or int(match[1]) != len(result) + 1:
            raise MigrationError(
                f"Missing, duplicate or invalid migration at {path.name}"
            )
        sql = expand(root, path)
        result.append(
            Migration(
                int(match[1]),
                match[2],
                transaction_body(sql),
                hashlib.sha256(sql.encode()).hexdigest(),
            )
        )
    if len(result) < HISTORY_VERSION:
        raise MigrationError("Incomplete release migration directory")
    return result
