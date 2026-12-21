import re

from .pages import ArcadeResult, Lookup, Params, content, number, plain


class CatalogError(Exception):
    """An invalid published entry cannot be sent to an Arcade client."""


def _services(fetch: Lookup, *, files=False, only=""):
    return fetch("services", include_files=files, service=only).services


def _entries(service: dict, section: str) -> list[tuple[str, str]]:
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


def _entry(service: dict, section: str, key: str) -> str:
    return next((v for k, v in _entries(service, section) if k.lower() == key), "")


def _version(service: dict) -> int | None:
    value = _entry(service, "definition", "rsrcvers").strip()
    return (
        int(value)
        if re.fullmatch(r"[0-9]{1,10}", value) and int(value) < 2**32
        else None
    )


def _manifest(service: dict) -> ArcadeResult:
    return plain("").model_copy(update={"catalog": {"files": service["files"] or []}})


def _index(fetch: Lookup, p: Params, request) -> ArcadeResult:
    mode = p.get("mode", "").lower() or "modified"
    if mode not in {"full", "files", "modified", "detect"}:
        return ArcadeResult(status=400)
    services = _services(fetch, files=mode == "files")
    since = number(p.get("since", "0"), bits=64)
    product = number(p["productid"]) if "productid" in p else None
    dist = number(p["distid"]) if "distid" in p else None
    features = set(request.features)
    if mode in {"files", "full"}:
        by_name = {s["key"].lower(): s for s in services}
        wanted = request.services
        services = [by_name[key] for key in wanted if key in by_name]
    else:

        def stamp(s: dict) -> int:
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


def serve(fetch: Lookup, request, p: Params) -> ArcadeResult:
    route = request.service_path
    if route == "index.aspx":
        return _index(fetch, p, request)
    if route == "resource.ver":
        return plain("").model_copy(
            update={
                "catalog": dict(
                    versions=[
                        (s["key"], v)
                        for s in _services(fetch)
                        if (v := _version(s)) is not None
                    ]
                )
            }
        )
    service, _, file = route.partition("/")
    if not service or not file or "\0" in route or ".." in route.split("/"):
        return ArcadeResult(status=404)
    if file == "rsrc2.dir":
        records = _services(fetch, files=True, only=service)
        if not records or _version(records[0]) is None:
            return ArcadeResult(status=404)
        return _manifest(records[0])
    version = -1
    folder, slash, filename = file.partition("/")
    if slash and folder.isascii() and folder.isdecimal():
        version = number(folder)
        file = filename
    row = fetch("resource", service=service, asset_path=file, version=version)
    return content(row.body, row.media_type) if row.status == 200 else row


def search(fetch: Lookup, p: Params) -> ArcadeResult:
    term = p.get("google_q", "")
    needle = term.strip().lower()
    count = min(10, number(p.get("google_num", "0"), bits=64))
    start = number(p.get("google_start", "0"), bits=64)
    matches = []
    if needle and count:
        for s in _services(fetch):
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


def news_id(fetch: Lookup, game: str) -> str:
    rows = _services(fetch, only=game)
    return _entry(rows[0], "detection", "nibid") if game and rows else ""
