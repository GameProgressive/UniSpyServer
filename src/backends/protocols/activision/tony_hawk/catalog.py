"""Validate and replace a Tony Hawk catalogue without deleting user uploads."""

import argparse
import base64
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.contracts import tony_hawk as wire

from . import data as storage


def _host(value: str) -> str:
    if value.lower() not in (wire.HOST, wire.HOST2):
        raise ValueError("Invalid catalog host")
    return value.lower()


def _path(value: str) -> str:
    if (
        not value.startswith("/")
        or len(value) > 256
        or any(part in ("", ".", "..") for part in value.split("/")[1:])
        or chr(92) in value
        or not value.isprintable()
    ):
        raise ValueError("Invalid catalog path")
    return value


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Motd(Entry):
    host: str
    path: str
    format: Literal["thug", "thug2"]
    message: str = Field(pattern=r"^[ -~]+$", max_length=25600)
    server_ip: int = Field(default=0, ge=0, lt=2**32)
    payload_file: str | None = None


class Asset(Entry):
    host: str
    path: str
    file: str


class Vault(Entry):
    root: str = Field(pattern=r"^[A-Za-z0-9_-]{1,23}$")
    filetype: Literal["cap", "cas", "cag", "cat"]


class Catalog(Entry):
    motds: list[Motd] = Field(default_factory=list)
    assets: list[Asset] = Field(default_factory=list)
    vaults: list[Vault] = Field(default_factory=list)
    upload_quota_bytes: int = Field(default=64 * 1024**2, gt=0, lt=1 << 63)
    upload_quota_files: int = Field(default=10_000, gt=0, lt=1 << 63)
    uploads_per_minute: int = Field(default=6, gt=0, lt=1 << 32)


def _read(base: Path, relative: str, limit: int) -> bytes:
    name = Path(relative)
    path = (base / name).resolve()
    if (
        name.is_absolute()
        or ".." in name.parts
        or not path.is_relative_to(base)
        or not path.is_file()
    ):
        raise ValueError("Invalid publication path")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Publication file exceeds limit")
    return data


def _assets(base: Path, catalog: Catalog) -> dict[tuple[str, str], bytes]:
    assets: dict[tuple[str, str], bytes] = {}
    total = 0

    def add(host: str, raw_path: str, body: bytes) -> None:
        nonlocal total
        path = _path(raw_path)
        key = (_host(host), path)
        total += len(body)
        if path == wire.UPLOAD or key in assets:
            raise ValueError("Duplicate or reserved path")
        if (
            len(assets) >= 4096
            or total > 16 * 1024**2
            or (path.startswith("/faces/") and len(body) > 32768)
        ):
            raise ValueError("Publication exceeds size limit")
        assets[key] = body

    for motd in catalog.motds:
        tail = (
            _read(base, motd.payload_file, 25600)
            if motd.payload_file is not None
            else b""
        )
        # Enforce storage limits here. The Frontend checks the encoded packet.
        if len(motd.message) + len(tail) > 25600:
            raise ValueError("MOTD source exceeds size limit")
        add(
            motd.host,
            motd.path,
            json.dumps(
                dict(
                    format=motd.format,
                    message=motd.message,
                    server_ip=motd.server_ip,
                    tail=base64.b64encode(tail).decode(),
                )
            ).encode(),
        )
    for asset in catalog.assets:
        add(asset.host, asset.path, _read(base, asset.file, wire.MAX_LIST))
    if len({v.root for v in catalog.vaults}) != len(catalog.vaults) or len(
        {v.filetype for v in catalog.vaults}
    ) != len(catalog.vaults):
        raise ValueError("Duplicate vault root or file type")
    for vault in catalog.vaults:
        prefix = f"/{vault.root}/"
        categories = {"Community"}
        for host, path in assets:
            if host != wire.HOST or not path.startswith(prefix):
                continue
            suffix = path[len(prefix) :]
            if suffix in ("dir_list.txt", "uploads.txt", "Community/dir_list.txt"):
                raise ValueError("Conflicting vault list")
            if suffix.endswith("/dir_list.txt"):
                category = suffix.removesuffix("/dir_list.txt")
                if not wire.COMPONENT.fullmatch(category):
                    raise ValueError("Invalid category")
                categories.add(category)
        listing = "".join(f"{category}\r\n" for category in sorted(categories)).encode()
        if len(listing) > wire.MAX_LIST:
            raise ValueError("Too many categories")
        add(wire.HOST, prefix + "dir_list.txt", listing)
    return assets


def publish_catalog(db: Session, path: Path) -> None:
    base = path.resolve().parent
    catalog = Catalog.model_validate_json(_read(base, path.name, 256 * 1024))
    assets = _assets(base, catalog)
    messages = {(_host(m.host), _path(m.path)) for m in catalog.motds}
    with db.begin_nested():
        storage.update_th_publication_settings(
            db, catalog.model_dump(exclude={"motds", "assets", "vaults"})
        )
        storage.delete_th_vaults(db)
        storage.delete_th_assets(db)
        if catalog.vaults:
            storage.insert_th_vaults(db, [v.model_dump() for v in catalog.vaults])
        if assets:
            storage.insert_th_assets(
                db,
                [
                    {
                        "host": host,
                        "path": path,
                        "body": data,
                        "is_motd": (host, path) in messages,
                    }
                    for (host, path), data in assets.items()
                ],
            )


if __name__ == "__main__":
    from backends.library.database.engine import get_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    options = parser.parse_args()
    with Session(get_engine()) as db, db.begin():
        publish_catalog(db, options.catalog)
