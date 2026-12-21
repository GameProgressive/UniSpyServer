"""Convert private offline files on a player device, without a database connection."""

import argparse
import hashlib
import json
import sys
from uuid import UUID

from core.contracts.web_services.altas.report import report_model
from frontends.library.passwords import enroll

from .atlas import validate_snapshot


def convert(kind: str, raw: bytes, connection: UUID | None = None) -> bytes:
    if kind == "md5":
        return hashlib.md5(raw, usedforsecurity=False).hexdigest().encode()
    if kind == "atlas" and connection is not None:
        report = validate_snapshot(raw, connection)
        return json.dumps(
            {
                "report_digest": hashlib.sha256(raw).hexdigest(),
                "snapshot": report_model.dump_python(report, mode="json"),
            }
        ).encode()
    if kind == "gamestats":
        records = json.loads(raw)
        if not isinstance(records, dict):
            raise ValueError
        for pid, secret in records.items():
            if not pid.isdecimal() or not isinstance(secret, str) or not secret:
                raise ValueError
            grant, envelope = enroll("gamespy", secret.encode())
            records[pid] = {"grant": grant, "envelope": envelope}
        return json.dumps(records).encode()
    if kind == "fesl":
        accounts = json.loads(raw)
        if not isinstance(accounts, list):
            raise ValueError
        for account in accounts:
            if not isinstance(account, dict) or "account_grant" in account:
                raise ValueError
            password = account.pop("password", None)
            if not isinstance(password, str) or not 1 <= len(password) <= 1024:
                raise ValueError
            account["account_grant"], account["grant_envelope"] = enroll(
                "fesl", password.encode()
            )
        return json.dumps(accounts, allow_nan=False).encode()
    if kind in ("medius", "nwn"):
        lines = []
        for line in raw.decode().splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, _, password = line.partition(":")
            if not name.strip() or not password.strip():
                raise ValueError
            if kind == "nwn":
                digest = hashlib.md5(
                    password.strip().encode(), usedforsecurity=False
                ).hexdigest()
                grant, envelope = enroll("nwn", digest.encode())
            else:
                grant, envelope = enroll("mas", password.strip().encode())
            lines.append(f"{name.strip()}:{grant}:{envelope}\n")
        return "".join(lines).encode()
    raise ValueError


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "kind", choices=["gamestats", "fesl", "medius", "nwn", "atlas", "md5"]
    )
    parser.add_argument("--connection", type=UUID)
    options = parser.parse_args()
    try:
        limit = (16 if options.kind == "md5" else 8) * 1024 * 1024
        payload = sys.stdin.buffer.read(limit + 1)
        if len(payload) > limit:
            raise ValueError
        sys.stdout.buffer.write(convert(options.kind, payload, options.connection))
    except (TypeError, ValueError, RecursionError):
        raise SystemExit(
            "Invalid offline data or missing ATLAS connection ID"
        ) from None
