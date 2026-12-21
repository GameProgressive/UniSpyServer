import hashlib
import hmac
import re
from email.message import Message
from email.parser import BytesHeaderParser
from urllib.parse import parse_qsl

from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.mail import Letter, MailRequest

MAX_MAIL = 203776
MLID = re.compile(r"w[0-9]{16}")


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


def letter(
    ident: int, sender: str, body: bytes, recipient: str | None = None
) -> Letter:
    head = re.split(rb"\r?\n\r?\n", body, 1)[0]
    if not body or len(body) > MAX_MAIL:
        return Letter(ident=ident)
    if recipient is None:
        try:
            body.decode()
        except UnicodeDecodeError:
            return Letter(ident=ident)
        if (
            b"\0" in head
            or (len(body) - len(head) if len(body) != len(head) else len(body)) > 148912
        ):
            return Letter(ident=ident)
    metadata: dict[str, str] = {}
    recipients: list[str] = []
    last = ""
    for line in head.decode(errors="replace").replace("\0", "").splitlines():
        if line.startswith((" ", "\t")):
            if last == "from" and recipient is None:
                return Letter(ident=ident)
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
                return Letter(ident=ident)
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
        return Letter(ident=ident)

    mid = metadata.get("message-id", metadata.get("messageid", "")).strip("<>")
    return Letter(
        message_id=mid if mid and mid.isascii() else None,
        ident=ident,
        valid=True,
        body=body,
        metadata=metadata,
        recipients=recipients,
    )


def prepare(request: Request):
    data = MailRequest()
    if request.path == "/internal/wiiconnect24/mail" and request.method == "POST":
        import base64
        import json

        try:
            args = json.loads(request.body)
            data.messages = [
                letter(
                    0,
                    args["sender_mlid"].strip(),
                    base64.b64decode(args["body_base64"], validate=True),
                    args["recipient_mlid"].strip(),
                )
            ]
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            pass
    if request.path.startswith("/cgi-bin/"):
        try:
            if request.path == "/cgi-bin/send.cgi":
                fields, messages = _multipart(request)
                data.fields = fields
                data.messages = [
                    letter(i, fields["mlid"], body) for i, body in messages
                ]
            else:
                data.fields = {
                    k: v.strip()
                    for k, v in parse_qsl(
                        request.body.decode(), keep_blank_values=True, max_num_fields=64
                    )
                }
        except ValueError:
            pass
        request = request.model_copy(update={"body": b"", "query": ""})
    return request.model_dump(mode="json") | data.model_dump(
        mode="json", exclude={"headers"}
    )


# Fixed wire format constant shared by all clients, unrelated to account hashes.
CHECK_KEY = bytes.fromhex("ce4cf29a3d6be1c2619172b5cb298c8972d450ad")


def check_reply(info: tuple[str, int, int, str], challenge: str) -> bytes:
    mlid, num, latest, interval = info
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
    return f"cd=100\nmsg=Success.\nres={signature}\nmail.flag={flag}\ninterval={interval}\n".encode()


def delivery(
    messages: list[bytes], size: int, total: int
) -> tuple[bytes, dict[str, str]]:
    import secrets

    boundary = "wc24-" + secrets.token_hex(12)
    report = f"cd=100\r\nmsg=Success.\r\nmailnum={len(messages)}\r\nmailsize={size}\r\nallnum={total}\r\n"
    parts = [("text/plain", b""), ("text/plain; charset=utf-8", report.encode())]
    parts.extend(("message/rfc822", message) for message in messages)
    out = bytearray()
    for ctype, payload in parts:
        out.extend(
            f"--{boundary}\r\nContent-Type: {ctype}\r\nContent-Length: {len(payload)}\r\n\r\n".encode()
        )
        out.extend(payload + b"\r\n")
    out.extend(f"--{boundary}--\r\n".encode())
    return bytes(out), {
        "content-type": f"multipart/mixed; boundary={boundary}",
        "server": "WiiConnect24",
    }


CGI = {"account": 310, "check": 320, "send": 330, "receive": 340, "delete": 350}


def render_status(action, result):
    base = CGI[action]
    code, message = {
        "ok": (100, "Success."),
        "invalid_id": (610, "Invalid Wii Friend Code."),
        "invalid_credentials": (310, "Invalid account credentials."),
        "duplicate": (211, "Duplicate registration."),
        "invalid": (base, "Unable to parse parameters."),
        "unknown": (321, "User not found."),
        "denied": (base + 1, "Authentication failed."),
    }[result.mail_outcome]
    fields = {"cd": code, "msg": message, **result.mail_fields}
    fields.update(
        {
            f"cd{key}": 100 if accepted else 330
            for key, accepted in result.accepted.items()
        }
    )
    return "".join(f"{key}={value}\n" for key, value in fields.items()).encode()
