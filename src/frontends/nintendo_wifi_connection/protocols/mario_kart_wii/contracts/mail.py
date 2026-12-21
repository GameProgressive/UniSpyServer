import base64
import hmac
import re

BOUNDARY = "Boundary-MKW-WC24-Compatible"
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
