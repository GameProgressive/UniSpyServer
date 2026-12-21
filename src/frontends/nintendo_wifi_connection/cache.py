"""HTTP cache validators for Nintendo asset listeners."""

import base64
import hashlib
import json
import re
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime

_TAG = re.compile(r'(?:W/)?("[!\x23-\x7e\x80-\xff]*")')
_DATE_FORMATS = (
    "%a, %d %b %Y %H:%M:%S GMT",
    "%A, %d-%b-%y %H:%M:%S GMT",
    "%a %b %d %H:%M:%S %Y",
)


def _http_date(raw: str) -> datetime | None:
    # Accept the two obsolete HTTP-date formats as well as IMF-fixdate. Do
    # not let a permissive mail-date parser ignore an extra, combined header.
    if not raw or len(raw) > 64 or not raw.isascii():
        return None
    for fmt in _DATE_FORMATS:
        try:
            date = datetime.strptime(raw.strip(), fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
        # strptime otherwise accepts an incorrect weekday and ignores it.
        expected = format_datetime(date, usegmt=True)[:3]
        if date.year >= 1970 and raw.strip()[:3] == expected:
            return date
    return None


def _matches(tags: str, etag: str) -> bool:
    """Weak comparison with a complete, valid list. Opaque tags may contain commas."""
    if tags.strip() == "*":
        return True
    pos = 0
    matched = False
    while pos < len(tags):
        if tags[pos] in " \t,":
            pos += 1
            continue
        tag = _TAG.match(tags, pos)
        if not tag:
            return False
        matched |= tag[1] == etag
        pos = tag.end()
        while pos < len(tags) and tags[pos] in " \t":
            pos += 1
        if pos < len(tags) and tags[pos] != ",":
            return False
    return matched


def exchange_asset(request, path, post, envelope, publication, *, wapp=False):
    if request.method == "POST" and request.path == publication:
        try:
            encoded = json.loads(request.body)["body_base64"]
            body = base64.b64decode(encoded.strip() if wapp else encoded, validate=True)
            envelope["asset_etag"] = '"' + hashlib.sha256(body).hexdigest() + '"'
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
            # Keep authorization and invalid publication responses in order.
            pass
    headers = request.headers
    envelope["headers"] = {
        k: v
        for k, v in envelope.get("headers", {}).items()
        if k not in ("if-none-match", "if-modified-since")
    }
    reply = post(path, envelope)
    if request.method not in ("GET", "HEAD") or reply.status != 200:
        return reply
    props = {k.lower(): v for k, v in reply.headers.items()}
    if "etag" not in props:
        return reply
    if "if-none-match" in headers:
        unchanged = _matches(headers["if-none-match"], props["etag"])
    else:
        since = headers.get("if-modified-since", "")
        try:
            date = _http_date(since) if wapp else parsedate_to_datetime(since)
            unchanged = (
                date is not None
                and date.timestamp()
                >= parsedate_to_datetime(props["last-modified"]).timestamp()
            )
        except (ValueError, OverflowError, OSError, KeyError, TypeError):
            unchanged = False
    if not unchanged:
        return reply
    keep = {"etag", "last-modified"}
    if wapp:
        keep.add("server")
    return reply.model_copy(
        update={
            "status": 304,
            "body": b"",
            "headers": {k: v for k, v in reply.headers.items() if k.lower() in keep},
        }
    )
