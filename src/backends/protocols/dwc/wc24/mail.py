"""WiiConnect24 mail protocol. Only local, registered Wii recipients are queued."""

import hashlib
import hmac
import json
import os
import re
import secrets
import string
from email.message import Message
from email.parser import BytesHeaderParser
from urllib.parse import parse_qsl

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

MAX_MAIL = 203776
MLID = re.compile(r"w[0-9]{16}")
# Fixed wire format constant shared by all clients, unrelated to account hashes.
CHECK_KEY = bytes.fromhex("ce4cf29a3d6be1c2619172b5cb298c8972d450ad")
CGI = {"account": 310, "check": 320, "send": 330, "receive": 340, "delete": 350}


def _random(length: int) -> str:
    return "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(length)
    )


def _digest(key: str, value: str) -> str:
    return hashlib.sha256(f"{key}\n{value}".encode()).hexdigest()


def _response(
    code: int = 100, msg: str = "Success.", status: int = 200, /, **fields: object
) -> Response:
    body = f"cd={code}\nmsg={msg}\n" + "".join(f"{k}={v}\n" for k, v in fields.items())
    return Response(
        status=status,
        body=body.encode(),
        headers={"content-type": "text/plain;charset=utf-8", "server": "WiiConnect24"},
    )


def _account(db: Session, key: str, mlid: str) -> Response:
    if not MLID.fullmatch(mlid):
        return _response(610, "Invalid Wii Friend Code.")
    passwd, check = _random(16), _random(32)
    inserted = db.scalar(
        text("""
        INSERT INTO dwc.wc24_accounts (mlid,password_hash,mlchkid_hash)
        VALUES (:id,:pw,:check) ON CONFLICT (mlid) DO NOTHING RETURNING mlid
    """),
        {"id": mlid, "pw": _digest(key, passwd), "check": _digest(key, check)},
    )
    if not inserted:
        return _response(211, "Duplicate registration.")
    return _response(mlid=mlid, passwd=passwd, mlchkid=check)


def _check(
    db: Session, key: str, check: str, challenge: str, interval: str
) -> Response:
    if not check or not challenge:
        return _response(320, "Unable to parse parameters.")
    mlid = db.scalar(
        text(
            "SELECT mlid FROM dwc.wc24_accounts WHERE mlchkid_hash=:check AND NOT disabled"
        ),
        {"check": _digest(key, check)},
    )
    if not mlid:
        return _response(321, "User not found.")
    num, latest = db.execute(
        text("SELECT count(*), max(id) FROM dwc.wc24_mail WHERE recipient_mlid=:id"),
        {"id": mlid},
    ).one()
    flag = "0" * 33
    if num:
        state = (
            f"wc24-mail-flag\n{mlid}\n".encode()
            + num.to_bytes(8, "big")
            + latest.to_bytes(8, "big")
        )
        flag = hashlib.sha256(state).hexdigest()[:33]
    payload = f"{challenge}\n{mlid}\n{flag}\n{interval}".encode()
    signature = hmac.new(CHECK_KEY, payload, "sha1").hexdigest()
    return _response(res=signature, **{"mail.flag": flag}, interval=interval)


def _multipart(request: Request) -> tuple[dict[str, str], list[tuple[int, bytes]]]:
    content = Message()
    content["Content-Type"] = request.headers.get("content-type", "")
    boundary = content.get_boundary()
    if (
        content.get_content_type() != "multipart/form-data"
        or not boundary
        or len(boundary) > 70
    ):
        raise ValueError
    divider = b"--" + boundary.encode("ascii")
    # Split only on delimiter lines. Do not decode MIME transfer encodings in
    # the opaque RFC 822 payload that will be returned to the receiver.
    if not request.body.startswith(divider + b"\r\n"):
        raise ValueError
    parts = (b"\r\n" + request.body).split(b"\r\n" + divider, 66)
    if len(parts) > 66 or parts[-1].rstrip(b"\r\n") != b"--":
        raise ValueError
    fields: dict[str, str] = {}
    messages: list[tuple[int, bytes]] = []
    for part in parts[1:-1]:
        head, sep, data = part[2:].partition(b"\r\n\r\n")
        if not sep or not part.startswith(b"\r\n") or len(head) > 8192:
            raise ValueError
        header = BytesHeaderParser().parsebytes(head)
        name = header.get_param("name", header="Content-Disposition")
        if not isinstance(name, str):
            continue
        if name == "mlid" and b"=" in data:
            for line in data.decode().splitlines():
                field, eq, value = line.partition("=")
                if eq and field.strip() in ("mlid", "passwd"):
                    fields[field.strip()] = value.strip()
        elif name in ("mlid", "passwd"):
            fields[name] = data.decode().strip()
        elif re.fullmatch(r"m[0-9]{1,10}", name) and int(name[1:]) <= 0xFFFFFFFF:
            messages.append((int(name[1:]), data))
    if not {"mlid", "passwd"} <= fields.keys() or len(messages) > 16:
        raise ValueError
    return fields, messages


def store(db: Session, sender: str, body: bytes, recipient: str | None = None) -> int:
    """Return deliveries, or -1 on malformed public mail. Preserve opaque operator messages."""
    head = re.split(rb"\r?\n\r?\n", body, 1)[0]
    if not body or len(body) > MAX_MAIL:
        return -1
    if recipient is None:
        try:
            body.decode()
        except UnicodeDecodeError:
            return -1
        if (
            b"\0" in head
            or (len(body) - len(head) if len(body) != len(head) else len(body)) > 148912
        ):
            return -1
    metadata: dict[str, str] = {}
    recipients: list[str] = []
    last = ""
    for line in head.decode(errors="replace").replace("\0", "").splitlines():
        if line.startswith((" ", "\t")):
            if last == "from" and recipient is None:
                return -1
            continue
        field, sep, value = line.partition(":")
        if not sep:
            continue
        last = field.strip().lower()
        value = value.strip()
        if last == "from" and recipient is None:
            expected = sender + "@wii.com"
            if last in metadata or value.lower() not in (
                expected,
                "<" + expected + ">",
            ):
                return -1
        if last in ("to", "cc", "bcc"):
            for match in MLID.finditer(value):
                address = match.group()
                if (
                    address != sender
                    and address not in recipients
                    and len(recipients) < 8
                ):
                    recipients.append(address)
        if (
            last
            in (
                "from",
                "subject",
                "to",
                "cc",
                "bcc",
                "content-type",
                "message-id",
                "messageid",
                "x-gamecd",
            )
            or last.startswith(("x-wii-", "x-nwc24-"))
        ) and len(last) < 64:
            metadata[last] = value[:256]
    if recipient is not None:
        recipients = [recipient]
    elif "from" not in metadata:
        return -1
    if not recipients:
        return 0
    mid = metadata.get("message-id", metadata.get("messageid", "")).strip("<>")
    saved = db.scalars(
        text("""
        INSERT INTO dwc.wc24_mail (sender_mlid,recipient_mlid,message_id,metadata,body)
        SELECT :sender, mlid, :mid, CAST(:metadata AS jsonb), :body
        FROM dwc.wc24_accounts WHERE mlid=ANY(:ids) AND NOT disabled ORDER BY mlid
        ON CONFLICT DO NOTHING RETURNING id
    """),
        {
            "sender": sender,
            "ids": recipients,
            "mid": mid if mid and mid.isascii() else None,
            "metadata": json.dumps(metadata),
            "body": body,
        },
    )
    return len(saved.all())


def _receive(db: Session, mlid: str, limit: int) -> Response:
    total = db.scalar(
        text("SELECT count(*) FROM dwc.wc24_mail WHERE recipient_mlid=:id"),
        {"id": mlid},
    )
    # Do not advance the delivery window until the recipient acknowledges
    # the previous batch. Clients delete a count, not individual message IDs.
    rows = db.execute(
        text("""
        SELECT id, body FROM dwc.wc24_mail WHERE recipient_mlid=:id
          AND (delivered_at IS NOT NULL)=EXISTS (
              SELECT 1 FROM dwc.wc24_mail WHERE recipient_mlid=:id AND delivered_at IS NOT NULL
          ) ORDER BY id LIMIT 64 FOR UPDATE
    """),
        {"id": mlid},
    )
    messages: dict[int, bytes] = {}
    size = 0
    for ident, data in rows:
        if size + len(data) > limit:
            break
        messages[ident] = bytes(data)
        size += len(data)
    if messages:
        db.execute(
            text("UPDATE dwc.wc24_mail SET delivered_at=now() WHERE id=ANY(:ids)"),
            {"ids": list(messages)},
        )
    boundary = "wc24-" + _random(24)
    report = f"cd=100\r\nmsg=Success.\r\nmailnum={len(messages)}\r\nmailsize={size}\r\nallnum={total}\r\n"
    parts = [("text/plain", b""), ("text/plain; charset=utf-8", report.encode())]
    parts.extend(("message/rfc822", message) for message in messages.values())
    out = bytearray()
    for ctype, payload in parts:
        out.extend(
            f"--{boundary}\r\nContent-Type: {ctype}\r\nContent-Length: {len(payload)}\r\n\r\n".encode()
        )
        out.extend(payload + b"\r\n")
    out.extend(f"--{boundary}--\r\n".encode())
    return Response(
        body=bytes(out),
        headers={
            "content-type": f"multipart/mixed; boundary={boundary}",
            "server": "WiiConnect24",
        },
    )


def dispatch(db: Session, request: Request, action: str) -> Response:
    key = os.getenv("UNISPY_WIICONNECT24_HASH_KEY", "").strip()
    if not key:
        return Response(status=503)
    messages = []
    try:
        if action == "send":
            fields, messages = _multipart(request)
        else:
            fields = {
                k: v.strip()
                for k, v in parse_qsl(
                    request.body.decode(), keep_blank_values=True, max_num_fields=64
                )
            }
    except ValueError:
        return _response(CGI[action], "Unable to parse parameters.", 400)
    mlid = fields.get("mlid", "")
    if action == "account":
        return _account(db, key, mlid)
    if action == "check":
        interval = os.getenv("UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES", "10")
        if (
            not re.fullmatch(r"[0-9]{1,10}", interval)
            or not 0 < int(interval) <= 0xFFFFFFFF
        ):
            return Response(status=503)
        response = _check(
            db, key, fields.get("mlchkid", ""), fields.get("chlng", ""), interval
        )
        for span in ("mail-download", "mail-check", "download"):
            response.headers[f"x-wii-{span}-span"] = interval
        return response
    passwd = fields.get("passwd", "")
    # Serialize receive/replay/delete against the same mailbox.
    valid = (
        MLID.fullmatch(mlid)
        and passwd
        and db.scalar(
            text("""
        SELECT mlid FROM dwc.wc24_accounts
        WHERE mlid=:id AND password_hash=:pw AND NOT disabled FOR NO KEY UPDATE
    """),
            {"id": mlid, "pw": _digest(key, passwd)},
        )
    )
    if not valid:
        return _response(CGI[action] + 1, "Authentication failed.")
    if action == "send":
        stored = 0
        codes = {}
        for ident, body in messages:
            count = store(db, mlid, body)
            codes[f"cd{ident}"] = 330 if count < 0 else 100
            stored += max(0, count)
        return _response(mailnum=stored, **codes)
    if action == "receive":
        raw = fields.get("maxsize", "")
        limit = int(raw) if re.fullmatch(r"[0-9]{1,19}", raw) else MAX_MAIL
        return _receive(db, mlid, min(MAX_MAIL, max(1, limit)))
    raw = fields.get("delnum", "")
    limit = int(raw) if re.fullmatch(r"[0-9]{1,19}", raw) else 0
    deleted = db.scalars(
        text("""
        DELETE FROM dwc.wc24_mail WHERE id IN (
            SELECT id FROM dwc.wc24_mail WHERE recipient_mlid=:id AND delivered_at IS NOT NULL
            ORDER BY id LIMIT :limit
        ) RETURNING id
    """),
        {"id": mlid, "limit": min(64, limit)},
    )
    return _response(deletenum=len(deleted.all()))
