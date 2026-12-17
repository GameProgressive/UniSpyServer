"""Mario Kart Wii title mail builders for the authenticated WC24 operator."""

import base64
import hmac
import re
from email.message import Message
from email.parser import BytesParser

from .formats import validate_board

BOUNDARY = "Boundary-MKW-WC24-Compatible"
DOWNLOAD = "BoundaryForDL200712201633/8128669"
OCTETS = "application/octet-stream"


def _authenticated(data: bytes) -> bytes:
    # Fixed title constant, not an operator credential.
    key = bytes.fromhex("8f912f8e32414d38a50e45cd7ccf781a07afa13b")
    return hmac.digest(key, data, "sha1") + data


def build_mail(data: dict) -> dict:
    sender, recipient = data["from_mlid"], data["to_mlid"]
    message_id, date = data["message_id"], data["date"]
    if not all(re.fullmatch(r"w[0-9]{16}", field) for field in (sender, recipient)):
        raise ValueError
    if not all(re.fullmatch(r"[\t -~]{1,256}", field) for field in (message_id, date)):
        raise ValueError
    mail = data["mail"]
    kind = mail["kind"]
    subject = kind
    tag = dwc_id = None
    attachments = []
    text = ""
    if kind in ("challenge", "challenge_script", "records"):
        dwc_id = mail["sender_dwc_id"]
        if type(dwc_id) is not int or not 0 <= dwc_id <= 0xFFFFFFFF:
            raise ValueError
        tag = 0
        if kind == "challenge":
            player = mail["friend_player_id"].to_bytes(8, "big")
            ghost = base64.b64decode(mail["ghost_base64"], validate=True)
            if not 0 < len(ghost) <= 0x2800:
                raise ValueError
            attachments = [
                ("attach0.bin", OCTETS, _authenticated(player)),
                ("attach1.bin", OCTETS, _authenticated(ghost)),
            ]
        elif kind == "challenge_script":
            subject = "challenge_s"
            attachments = [("attach0.bin", OCTETS, dwc_id.to_bytes(4, "big"))]
        else:
            tag = mail["slot"] + 1
            records = base64.b64decode(mail["body_base64"], validate=True)
            if tag not in range(1, 5) or len(records) != 0x430:
                raise ValueError
            attachments = [("attach0.bin", OCTETS, _authenticated(records))]
    elif kind == "inv_reply":
        raw = base64.b64decode(mail["payload_base64"], validate=True)
        if len(raw) != 36:
            raise ValueError
        attachments = [("attach0.bin", OCTETS, raw)]
    elif kind == "visible_invite":
        subject = "Mario Kart Wii"
        tag = mail["tag"]
        text = mail["text"]
        if tag not in range(5, 9):
            raise ValueError
        for key, name, ctype in (
            ("letterform", "letter", "application/x-wii-msgboard"),
            ("picture", "picture", "image/x-wii-picture"),
        ):
            if payload := mail.get(key + "_attachment_base64"):
                attachments.append(
                    (name + ".wii", ctype, base64.b64decode(payload, validate=True))
                )
    else:
        raise ValueError
    app = "0-00000001-0001" if kind == "visible_invite" else "0-524D4350-0001"
    headers = [
        f"Date: {date}",
        f"From: {sender}@wii.com",
        f"To: {recipient}@wii.com",
        f"Message-Id: <{message_id}>",
        f"Subject: {subject}",
        "MIME-Version: 1.0",
        f"X-Wii-AppId: {app}",
    ]
    if tag is not None:
        headers.append(f"X-Wii-Tag: {tag:08X}")
    if dwc_id is not None:
        headers.append(f"X-Wii-DWCId: {dwc_id:08X}")
    if kind == "challenge_script":
        headers.append("X-Wii-Cmd: 00080000")
    if kind == "visible_invite" and mail.get("no_reply", True):
        headers.append("X-Wii-MB-NoReply: -")
    headers.extend(
        [
            f'Content-Type: multipart/mixed; boundary="{BOUNDARY}"',
            "",
            f"--{BOUNDARY}",
            "Content-Type: text/plain; charset=utf-16BE",
            "Content-Transfer-Encoding: base64",
            "",
            "",
        ]
    )
    encoded = base64.encodebytes(text.encode("utf-16-be")).replace(b"\n", b"\r\n")
    result = bytearray(
        ("\r\n".join(headers).encode() + encoded).rstrip(b"\r\n") + b"\r\n"
    )
    for filename, ctype, content in attachments:
        result.extend(
            (
                f"--{BOUNDARY}\r\nContent-Type: {ctype}\r\nContent-Transfer-Encoding: binary\r\n"
                f'Content-Disposition: attachment; filename="{filename}"\r\n\r\n'
            ).encode()
        )
        result.extend(content + b"\r\n")
    result.extend(f"--{BOUNDARY}--\r\n".encode())
    if len(result) > 203776:
        raise ValueError
    return {
        "sender_mlid": sender,
        "recipient_mlid": recipient,
        "subject": subject,
        "body_base64": base64.b64encode(result).decode(),
    }


def message_type(payload: bytes) -> str:
    """Check the two nested MIME profiles used by messagedl. Require trusted assets."""
    delimiter = b"--" + DOWNLOAD.encode()
    if not payload.startswith(delimiter) or not payload.rstrip().endswith(
        delimiter + b"--"
    ):
        raise ValueError
    parts = payload.split(delimiter, 8)
    if len(parts) > 8:
        raise ValueError
    inner = parts[-2].lstrip(b"\r\n").partition(b"\r\n\r\n")[2]
    mail = BytesParser().parsebytes(inner)
    for header, value in (
        ("X-Wii-AppId", "3-524D4350-3031"),
        ("X-Wii-Cmd", "00042019"),
        ("X-Wii-Tag", "00001000"),
    ):
        if mail.get(header) != value:
            raise ValueError
    if mail.get("X-Wii-IconNew", "524D4350") != "524D4350":
        raise ValueError
    if (
        mail.get_content_type() != "multipart/mixed"
        or not mail.is_multipart()
        or mail.defects
    ):
        raise ValueError
    body_parts = mail.get_payload()
    if not isinstance(body_parts, list) or len(body_parts) != 2:
        raise ValueError
    text = mail.get_payload(0)
    attachment = mail.get_payload(1)
    if not isinstance(text, Message) or not isinstance(attachment, Message):
        raise TypeError
    raw = text.get_payload(decode=True)
    content = attachment.get_payload(decode=True)
    if (
        text.get_content_type() != "text/plain"
        or text.get_content_charset() != "utf-16be"
        or text.defects
        or attachment.defects
        or not isinstance(raw, bytes)
        or not isinstance(content, bytes)
    ):
        raise ValueError
    raw.decode("utf-16-be")
    if attachment.get_content_type() == "application/x-wii-msgboard":
        if (
            not content.startswith(b"\x55\xaa\x38\x2d")
            or len(parts) != 4
            or mail.get("X-Wii-MB-NoReply") != "1"
            or mail.get("X-Wii-IconNew") != "524D4350"
            or mail.get("X-Wii-MB-OptOut") != "1"
            or mail.get("MIME-Version") != "1.0"
            or mail.get("Content-Transfer-Encoding") != "base64"
            or not all(
                mail.get(key)
                for key in (
                    "From",
                    "To",
                    "Date",
                    "Subject",
                    "Message-ID",
                    "X-Wii-AltName",
                )
            )
            or not attachment.get_filename()
            or attachment.get_filename() != attachment.get_param("name")
        ):
            raise ValueError
        base64.b64decode(mail["X-Wii-AltName"], validate=True).decode("utf-16-be")
        validate_board(content)
        return "text/plain"
    if (
        attachment.get_content_type() != OCTETS
        or len(content) != 4
        or mail.get("X-Wii-MB-NoReply") != "-"
        or b"message/rfc822" not in parts[-2].split(b"\r\n\r\n", 1)[0].lower()
        or mail.get("X-Wii-MB-OptOut")
    ):
        raise ValueError
    return f'multipart/mixed; boundary="{DOWNLOAD}"'
