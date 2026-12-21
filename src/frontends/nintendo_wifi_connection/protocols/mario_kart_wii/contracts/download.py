"""Mario Kart Wii title mail builders for the authenticated WC24 operator."""

import base64
from email.message import Message
from email.parser import BytesParser

from .formats import validate_board

DOWNLOAD = "BoundaryForDL200712201633/8128669"
OCTETS = "application/octet-stream"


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
