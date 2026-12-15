"""Validate and replace a Tony Hawk catalogue without deleting user uploads."""

import argparse
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import wire


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Motd(Entry):
    host: str
    path: str
    format: Literal["thug", "thug2"]
    message: str
    server_ip: int = 0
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
        path = wire.normalize_path(raw_path)
        key = (wire.normalize_host(host), path)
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
        add(
            motd.host,
            motd.path,
            wire.motd(motd.format, motd.message, motd.server_ip, tail),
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
    with db.begin_nested():
        db.execute(
            text("""
            UPDATE activision.th_publication_settings SET
                upload_quota_bytes=:upload_quota_bytes,
                upload_quota_files=:upload_quota_files,
                uploads_per_minute=:uploads_per_minute WHERE singleton
        """),
            catalog.model_dump(exclude={"motds", "assets", "vaults"}),
        )
        db.execute(text("DELETE FROM activision.th_vaults"))
        db.execute(text("DELETE FROM activision.th_assets"))
        if catalog.vaults:
            db.execute(
                text("""
                INSERT INTO activision.th_vaults(root,filetype) VALUES (:root,:filetype)
            """),
                [v.model_dump() for v in catalog.vaults],
            )
        if assets:
            db.execute(
                text("""
                INSERT INTO activision.th_assets(host,path,body) VALUES (:host,:path,:body)
            """),
                [
                    {"host": host, "path": path, "body": data}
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
