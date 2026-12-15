"""Tony Hawk Underground HTTP content, vault uploads and review."""

import json
import re
import secrets
from dataclasses import asdict

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

from . import wire


def _response(body: bytes, *, plain: bool) -> Response:
    return Response(
        body=body,
        headers={
            "Content-Type": "text/plain; charset=windows-1252"
            if plain
            else "application/octet-stream",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _upload(db: Session, request: Request) -> Response:
    if len(request.body) > wire.MAX_REQUEST:
        return Response(status=413)
    # A row lock serializes quota checks across backend workers and against
    # publication replacement. Include unsuccessful uploads in the rate limit.
    limits = db.execute(
        text("""
        SELECT upload_quota_files,upload_quota_bytes,uploads_per_minute
        FROM activision.th_publication_settings WHERE singleton FOR UPDATE
    """)
    ).one_or_none()
    if not limits:
        return Response(status=503)
    db.execute(
        text("""
        DELETE FROM activision.th_upload_rate
        WHERE started_at <= clock_timestamp() - interval '60 seconds'
    """)
    )
    if not db.scalar(
        text("""
        INSERT INTO activision.th_upload_rate AS r(client_ip) VALUES (:ip)
        ON CONFLICT (client_ip) DO UPDATE SET attempts=r.attempts+1
        WHERE r.attempts < :limit RETURNING attempts
    """),
        {"ip": request.client_ip, "limit": limits.uploads_per_minute},
    ):
        return Response(status=429)
    try:
        fields, filename, body = wire.multipart(
            request.headers.get("content-type", ""), request.body
        )
        item = wire.Upload.parse(fields, filename, body)
    except ValueError:
        return Response(status=400)
    vaults = dict(
        db.execute(text("SELECT filetype,root FROM activision.th_vaults")).all()
    )
    if not vaults:
        return Response(status=503)
    if item.filetype not in vaults:
        return Response(status=400)
    count, total = db.execute(
        text("""
        SELECT count(*), coalesce(sum(octet_length(body)),0) FROM activision.th_uploads
    """)
    ).one()
    if (
        count >= limits.upload_quota_files
        or total + len(body) > limits.upload_quota_bytes
    ):
        return Response(status=507)
    db.execute(
        text("""
        INSERT INTO activision.th_uploads(root,filename,upload,body)
        VALUES (:root,:name,CAST(:metadata AS jsonb),:body)
    """),
        {
            "root": vaults[item.filetype],
            "name": f"{secrets.token_hex(8)}.{item.filetype}",
            "metadata": json.dumps(asdict(item)),
            "body": body,
        },
    )
    return _response(b"OK\r\n", plain=True)


def _listing(db: Session, root: str, filetype: str, published: bool) -> Response:
    rows = db.execute(
        text("""
        SELECT filename,upload,octet_length(body) AS size
        FROM activision.th_uploads
        WHERE root=:root AND published=:published AND upload->>'filetype'=:type
        ORDER BY created_at DESC,filename LIMIT 1024
    """),
        {"root": root, "type": filetype, "published": published},
    )
    output = bytearray()
    for row in rows:
        try:
            upload = wire.Upload(**row.upload)
            line = upload.listing(row.filename, published=published, size=row.size)
        except (ValueError, TypeError, KeyError):
            return Response(status=503)
        if len(output) + len(line) > wire.MAX_LIST:
            break
        output.extend(line)
    return _response(bytes(output), plain=True)


def _vault(db: Session, request: Request, path: str) -> Response:
    root, _, suffix = path[1:].partition("/")
    info = db.execute(
        text("""
        SELECT filetype, EXISTS (
            SELECT FROM activision.th_reviewers WHERE client_ip=:ip
        ) AS reviewer FROM activision.th_vaults WHERE root=:root
    """),
        {"root": root, "ip": request.client_ip},
    ).one_or_none()
    if not info:
        return Response(status=404)
    if suffix == "Community/dir_list.txt":
        return _listing(db, root, info.filetype, True)
    if suffix == "uploads.txt":
        if not info.reviewer:
            return Response(status=404)
        return _listing(db, root, info.filetype, False)
    # The verifier appends the entire pending row to the URL.
    name = suffix.removeprefix("Community/").split(":", 1)[0]
    if not re.fullmatch(r"[a-zA-Z0-9.]{1,23}", name):
        return Response(status=404)
    body = db.scalar(
        text("""
        SELECT body FROM activision.th_uploads
        WHERE root=:root AND filename=:name AND upload->>'filetype'=:type
        AND (published OR :review)
    """),
        {
            "root": root,
            "name": name,
            "type": info.filetype,
            "review": info.reviewer and not suffix.startswith("Community/"),
        },
    )
    return (
        _response(bytes(body), plain=False)
        if body is not None
        else Response(status=404)
    )


def handle(db: Session, request: Request) -> Response:
    try:
        host = wire.normalize_host(request.headers.get("host", ""))
    except ValueError:
        return Response(status=404)
    if request.path == wire.UPLOAD:
        if request.method != "POST":
            return Response(status=405)
        return _upload(db, request) if host == wire.HOST else Response(status=404)
    if request.method not in ("GET", "HEAD"):
        return Response(status=405)
    try:
        path = wire.normalize_path(request.path)
    except ValueError:
        return Response(status=400)
    asset = db.scalar(
        text("""
        SELECT body FROM activision.th_assets WHERE host=:host AND path=:path
    """),
        {"host": host, "path": path},
    )
    if asset is not None:
        return _response(bytes(asset), plain=path.endswith(".txt"))
    return _vault(db, request, path) if host == wire.HOST else Response(status=404)
