"""Service discovery, INI manifests, resource downloads and search."""

import json
import re
from urllib.parse import quote_plus, unquote

from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from core.contracts.gateway import Response

from .common import Params, content, number, plain


class CatalogError(Exception):
    """An invalid published entry cannot be sent to an Arcade client."""


def _services(db: Session, *, files: bool = False, only: str = "") -> list[RowMapping]:
    # The correlated aggregate keeps metadata and digests at a single snapshot
    # without fetching binary resources for discovery queries.
    rows = db.execute(
        text("""
        SELECT s.*,CASE WHEN :files THEN (
            SELECT jsonb_agg(jsonb_build_object('name',f.name,'mandatory',f.mandatory,
                   'download_time',f.download_time,'md5',f.md5,'size',octet_length(f.body))
                   ORDER BY f.display_order,f.name)
            FROM gamespy.arcade_service_files f WHERE f.service_key=s.key
        ) END AS files FROM gamespy.arcade_services s
        WHERE enabled AND (:key='' OR lower(key)=lower(:key)) ORDER BY s.key
    """),
        {"files": files, "key": only},
    )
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


def _manifest(service: RowMapping) -> Response:
    output = []
    for i, file in enumerate(service["files"] or []):
        output.append(
            f"[{i}]\r\nfilename={file['name']}\r\nmd5={file['md5']}\r\naver=-1\r\nsver=-1\r\ndelete=0\r\n"
            f"mand={file['mandatory']}\r\ndltime={file['download_time']}\r\nwritefail=0\r\nsize={file['size']}\r\n"
        )
    return plain("".join(output))


def _index(db: Session, p: Params) -> Response:
    mode = p.get("mode", "").lower() or "modified"
    if mode not in {"full", "files", "modified", "detect"}:
        return Response(status=400)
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
    output = []
    for s in services:
        key = s["key"]
        if mode == "modified":
            output.append(
                f"{key} - {s['detection_modified']} {s['definition_modified']} {s['files_modified']}\n"
            )
        elif mode == "files":
            output.append(
                f"[{key}]\nfmt={s['files_modified']}\nfsvid={s['file_set_version']}\n"
            )
            for item in s["files"] or []:
                output.append(
                    f"{item['name']}={item['mandatory']}\\{item['download_time']}\\{item['md5']}\n"
                )
        else:
            section, label = (
                ("detection", "dmt") if mode == "detect" else ("definition", "fpmt")
            )
            output.append(f"[{key}]\n{label}={s[section + '_modified']}\n")
            output.extend(f"{k}={v}\n" for k, v in _entries(s, section))
    return plain("".join(output), attachment=True)


def serve(db: Session, path: str, p: Params) -> Response:
    route = unquote(path.removeprefix("/software/services/"), errors="strict")
    if route == "index.aspx":
        return _index(db, p)
    if route == "resource.ver":
        return plain(
            "".join(
                f"[{s['key']}]\r\nrsrcvers={v}\r\n"
                for s in _services(db)
                if (v := _version(s)) is not None
            )
        )
    service, _, file = route.partition("/")
    if not service or not file or "\0" in route or ".." in route.split("/"):
        return Response(status=404)
    if file == "rsrc2.dir":
        records = _services(db, files=True, only=service)
        if not records or _version(records[0]) is None:
            return Response(status=404)
        return _manifest(records[0])
    version = -1
    folder, slash, filename = file.partition("/")
    if slash and folder.isascii() and folder.isdecimal():
        version = number(folder)
        file = filename
    row = db.execute(
        text("""
        SELECT f.body,f.content_type FROM gamespy.arcade_services s
        JOIN gamespy.arcade_service_files f ON f.service_key=s.key
        WHERE s.enabled AND lower(s.key)=lower(:key) AND lower(f.name)=lower(:name)
          AND (:version=-1 OR s.file_set_version=:version)
    """),
        {"key": service, "name": file, "version": version},
    ).first()
    return content(bytes(row.body), row.content_type) if row else Response(status=404)


def search(db: Session, p: Params) -> Response:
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
    results = [
        {
            "N": i,
            "U": "http://www.gamespyarcade.com/software/gamenews.asp?Game="
            + quote_plus(key),
            "T": title,
            "S": "",
            "RK": i,
            "LANG": "en",
            "L": 1,
        }
        for i, (key, title) in enumerate(matches[start : start + count], start)
    ]
    payload = {
        "GSP": {
            "TM": "0.0",
            "Q": term,
            "RES": {
                "SN": start + 1 if results else 0,
                "EN": start + len(results),
                "M": len(matches),
                "R": results,
            },
        }
    }
    body = json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    return content(
        f"callback.success({body});\r\n".encode(), "text/javascript; charset=utf-8"
    )


def news_id(db: Session, game: str) -> str:
    rows = _services(db, only=game)
    return _entry(rows[0], "detection", "nibid") if game and rows else ""
