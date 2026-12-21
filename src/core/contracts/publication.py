"""Prepared binary catalogues exchanged offline between the two roles."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Prepared(BaseModel):
    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64", strict=True
    )


class DnasEntry(Prepared):
    region: Literal["eu", "us", "gai"]
    endpoint: Literal["connect", "others"]
    title: bytes = Field(min_length=8, max_length=8)
    kind: bytes = Field(min_length=4, max_length=4)
    body: bytes = Field(min_length=1, max_length=1024**2)


class DnasCatalog(Prepared):
    error: bytes = Field(min_length=1, max_length=1024**2)
    entries: list[DnasEntry] = Field(max_length=4096)


class Vault(Prepared):
    root: str = Field(min_length=1, max_length=23)
    filetype: Literal["cap", "cas", "cag", "cat"]


class Asset(Prepared):
    category: Literal["asset", "portrait"] = "asset"
    host: str
    path: str
    body: bytes
    is_motd: bool


class HawkCatalog(Prepared):
    vaults: list[Vault]
    assets: list[Asset] = Field(max_length=4096)
    upload_quota_bytes: int = Field(gt=0, lt=1 << 63)
    upload_quota_files: int = Field(gt=0, lt=1 << 63)
    uploads_per_minute: int = Field(gt=0, lt=1 << 32)
