"""Service discovery, INI manifests, resource downloads and search."""

import re
from urllib.parse import unquote

from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from core.contracts.gamespy.arcade_results import ArcadeResult

from . import data as storage
from .common import Params, content, number, plain


class CatalogError(Exception):
    """An invalid published entry cannot be sent to an Arcade client."""


def _services(db: Session, *, files: bool = False, only: str = "") -> list[RowMapping]:
    # The correlated aggregate keeps metadata and digests at a single snapshot
    # without fetching binary resources for discovery queries.
    rows = storage.select_arcade_service_files(db, {"files": files, "key": only})
    return list(rows.mappings())


def _entries(service: RowMapping, section: str) -> list[tuple[str, str]]:
    result = []
    for item in service[section]:
        if not isinstance(item, dict):
            raise CatalogError("Malformed Arcade section")
        key, value = item.get("key"), item.get("value")
        if (
            not isinstance(key, str)
            or not isinstance(value, str)
            or not key
            or "=" in key
            or re.search(r"[\r\n]", key + value)
        ):
            raise CatalogError("Malformed Arcade entry")
        result.append((key, value))
    return result


def _entry(service: RowMapping, section: str, key: str) -> str:
    return next((v for k, v in _entries(service, section) if k.lower() == key), "")


def _version(service: RowMapping) -> int | None:
    value = _entry(service, "definition", "rsrcvers").strip()
    return (
        int(value)
        if re.fullmatch(r"[0-9]{1,10}", value) and int(value) < 2**32
        else None
    )


def _manifest(service: RowMapping) -> ArcadeResult:
    return plain("").model_copy(update={"catalog": {"files": service["files"] or []}})


def _index(db: Session, p: Params) -> ArcadeResult:
    mode = p.get("mode", "").lower() or "modified"
    if mode not in {"full", "files", "modified", "detect"}:
        return ArcadeResult(status=400)
    services = _services(db, files=mode == "files")
    since = number(p.get("since", "0"), bits=64)
    product = number(p["productid"]) if "productid" in p else None
    dist = number(p["distid"]) if "distid" in p else None
    features = {
        v.strip().lower()
        for v in re.split(r"[\\,;]", p.get("featureids", ""))
        if v.strip()
    }
    if mode in {"files", "full"}:
        by_name = {s["key"].lower(): s for s in services}
        wanted = dict.fromkeys(
            k.strip().lower() for k in p.get("services", "").split("\\")
        )
        services = [by_name[key] for key in wanted if key in by_name]
    else:

        def stamp(s: RowMapping) -> int:
            if mode == "detect":
                return s["detection_modified"]
            return max(
                s["detection_modified"], s["definition_modified"], s["files_modified"]
            )

        services = [
            s
            for s in services
            if stamp(s) > since
            and (s["product_ids"] is None or product in s["product_ids"])
            and (not s["distribution_ids"] or dist in s["distribution_ids"])
            and (
                not s["feature_ids"]
                or any(v.lower() in features for v in s["feature_ids"])
            )
        ]
        services.sort(key=lambda s: (-stamp(s), s["key"]))
    section = "detection" if mode == "detect" else "definition"
    entries = [
        dict(
            key=s["key"],
            detection_modified=s["detection_modified"],
            definition_modified=s["definition_modified"],
            files_modified=s["files_modified"],
            file_set_version=s["file_set_version"],
            files=s["files"] if mode == "files" else [],
            entries=_entries(s, section) if mode in ("full", "detect") else [],
        )
        for s in services
    ]
    return plain("", attachment=True).model_copy(
        update={"catalog": dict(mode=mode, services=entries)}
    )


def serve(db: Session, path: str, p: Params) -> ArcadeResult:
    route = unquote(path.removeprefix("/software/services/"), errors="strict")
    if route == "index.aspx":
        return _index(db, p)
    if route == "resource.ver":
        return plain("").model_copy(
            update={
                "catalog": dict(
                    versions=[
                        (s["key"], v)
                        for s in _services(db)
                        if (v := _version(s)) is not None
                    ]
                )
            }
        )
    service, _, file = route.partition("/")
    if not service or not file or "\0" in route or ".." in route.split("/"):
        return ArcadeResult(status=404)
    if file == "rsrc2.dir":
        records = _services(db, files=True, only=service)
        if not records or _version(records[0]) is None:
            return ArcadeResult(status=404)
        return _manifest(records[0])
    version = -1
    folder, slash, filename = file.partition("/")
    if slash and folder.isascii() and folder.isdecimal():
        version = number(folder)
        file = filename
    row = storage.select_arcade_services(
        db, {"key": service, "name": file, "version": version}
    ).first()
    return (
        content(bytes(row.body), row.content_type) if row else ArcadeResult(status=404)
    )


def search(db: Session, p: Params) -> ArcadeResult:
    term = p.get("google_q", "")
    needle = term.strip().lower()
    count = min(10, number(p.get("google_num", "0"), bits=64))
    start = number(p.get("google_start", "0"), bits=64)
    matches = []
    if needle and count:
        for s in _services(db):
            title = _entry(s, "definition", "fullname") or _entry(
                s, "detection", "commonname"
            )
            if title and (needle in title.lower() or needle in s["key"].lower()):
                matches.append((s["key"], title))
        matches.sort(key=lambda row: (row[1].lower(), row[0]))
    return content(b"", "text/javascript; charset=utf-8").model_copy(
        update={
            "catalog": dict(
                search=[term, start, len(matches), matches[start : start + count]]
            )
        }
    )


def news_id(db: Session, game: str) -> str:
    rows = _services(db, only=game)
    return _entry(rows[0], "detection", "nibid") if game and rows else ""
