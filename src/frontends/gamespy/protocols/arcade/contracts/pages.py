import re
from typing import Callable

from core.contracts.gamespy.arcade_results import ArcadeResult
from core.contracts.gateway import Message

Lookup = Callable[..., ArcadeResult]


class ArcadeFields(Message):
    download_id: int | None = None
    pairs: list[tuple[str, str]]
    params: dict[str, str]
    search: dict[str, str] = {}
    error: str = ""
    upload: bytes | None = None
    size: int = 0
    service_path: str = ""
    services: list[str] = []
    features: list[str] = []


class Page(ArcadeFields):
    path: str
    method: str
    query: str = ""
    body: bytes = b""


TEXT = "text/plain; charset=Windows-1252"
Params = dict[str, str]


def number(value: str, *, signed: bool = False, bits: int = 32) -> int:
    if not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError("Invalid number")
    n = int(value)
    bound = 2 ** (bits - int(signed))
    if not (-bound if signed else 0) <= n < bound:
        raise ValueError("Out of range")
    return n


def content(
    body: bytes, mime: str = TEXT, *, attachment: bool = False, cache: str = "no-cache"
) -> ArcadeResult:
    if len(body) > 16 * 1024 * 1024:
        return ArcadeResult(status=503)
    headers = {"content-type": mime, "cache-control": cache}
    if attachment:
        headers["content-disposition"] = "attachment; filename=info.txt"
    return ArcadeResult(body=body, headers=headers)


def plain(body: str, *, attachment: bool = False) -> ArcadeResult:
    return content(b"", attachment=attachment).model_copy(
        update={"catalog": dict(text=body)}
    )


def redirect(location: str) -> ArcadeResult:
    return ArcadeResult(status=302, headers={"location": location})
