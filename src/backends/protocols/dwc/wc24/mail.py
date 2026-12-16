"""WiiConnect24 mail protocol. Only local, registered Wii recipients are queued."""

from core.settings import runtime_options
import hashlib
import hmac
import json
import re
import secrets
import string

from sqlalchemy import text
from sqlalchemy.orm import Session

import core.contracts.dwc.wc24_requests as fnt
from core.contracts.dwc.http import Response
from core.contracts.dwc.mail import Letter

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


def store(db: Session, sender: str, letter: Letter) -> int:
    if not letter.valid or not 0 < len(letter.body) <= MAX_MAIL:
        return -1
    metadata, recipients, body = letter.metadata, letter.recipients, letter.body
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


def dispatch(db: Session, request: fnt.WiiConnect24Request, action: str) -> Response:
    key = runtime_options.get("UNISPY_WIICONNECT24_HASH_KEY", "").strip()
    if not key:
        return Response(status=503)
    fields = request.command.fields
    messages = request.command.messages
    if fields is None:
        return _response(CGI[action], "Unable to parse parameters.", 400)
    mlid = fields.get("mlid", "")
    if action == "account":
        return _account(db, key, mlid)
    if action == "check":
        interval = runtime_options.get(
            "UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES", "10"
        )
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
        for body in messages:
            ident = body.ident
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
