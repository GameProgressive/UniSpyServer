"""Gen V Game Sync sessions, account registration and save synchronization."""

import binascii
import hashlib
import hmac
import os
import secrets
import struct
from urllib.parse import parse_qs

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

_PREFIX = "UNISPY_PKMN_GAMESYNC_"
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_GET = {
    "sleepily.bitlist",
    "account.playstatus",
    "savedata.download",
    "savedata.getbw",
    "worldbattle.download",
}
_POST = {
    "account.create.upload",
    "account.createdata",
    "savedata.download.finish",
    "savedata.upload",
    "worldbattle.upload",
}


def game_sync_id(pid: int) -> str:
    checksum = binascii.crc_hqx(pid.to_bytes(4, "little"), 0xFFFF)
    value = pid | checksum << 32
    return "".join(_ALPHABET[(value >> i) & 31] for i in range(0, 50, 5))


def valid_id(value: str) -> bool:
    if len(value) != 10 or any(ch not in _ALPHABET for ch in value):
        return False
    pid = sum(_ALPHABET.index(ch) << (i * 5) for i, ch in enumerate(value)) & 0xFFFFFFFF
    return game_sync_id(pid) == value


def issue_session(db: Session, owner_id: str, ttl: int = 300) -> str:
    """Obtain a short-lived Game Sync credential for a verified owner."""
    if not owner_id.strip() or not 0 < ttl <= 86400:
        raise ValueError("Invalid owner or session lifetime")
    token = secrets.token_hex(16)
    db.execute(text("DELETE FROM dwc.pkmn_gamesync_sessions WHERE expires_at <= now()"))
    db.execute(
        text("""
        INSERT INTO dwc.pkmn_gamesync_sessions (owner_id, token_digest, expires_at)
        VALUES (:owner, :digest, now() + :ttl * interval '1 second')
    """),
        {
            "owner": owner_id,
            "digest": hashlib.sha256(token.encode()).digest(),
            "ttl": ttl,
        },
    )
    return token


def _enabled(name: str, default: bool = False) -> bool:
    return os.getenv(_PREFIX + name, str(default)).strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _reply(code: int = 0, payload: bytes = b"") -> Response:
    return Response(
        body=struct.pack("<I124x", code) + payload,
        headers={"Content-Type": "text/plain"},
    )


def _number(value: str | None) -> int | None:
    if value is None:
        return None
    if (
        not value.isascii()
        or not value.removeprefix("-").isdigit()
        or not -(2**31) <= int(value) < 2**31
    ):
        raise ValueError
    return int(value)


def handle(db: Session, request: Request) -> Response:
    if request.path != "/dsio/gw":
        return Response(status=404)
    if request.method not in ("GET", "POST"):
        return Response(status=405)
    expected = os.getenv(_PREFIX + "BASIC_AUTH_HEADER")
    if not expected or not expected.startswith("Basic ") or not expected[6:].strip():
        return Response(status=503)
    if not hmac.compare_digest(
        request.headers.get("authorization", "").encode(), expected.encode()
    ):
        return Response(status=401)
    try:
        params = parse_qs(request.query, keep_blank_values=True, max_num_fields=32)
        if any(len(values) != 1 for values in params.values()):
            return Response(status=400)
        query = {k: v[0] for k, v in params.items()}
        gsid = query["gsid"].strip().upper()
        token = query["tok"]
        op = query["p"]
        rom = _number(query.get("rom"))
        lang = _number(query.get("langcode"))
        dream = _number(query.get("dreamw", "1"))
    except (KeyError, ValueError):
        return Response(status=400)
    owner = db.scalar(
        text("""
        SELECT owner_id FROM dwc.pkmn_gamesync_sessions
        WHERE token_digest=:digest AND expires_at > now()
    """),
        {"digest": hashlib.sha256(token.encode()).digest()},
    )
    if owner is None:
        return Response(status=401)
    if op not in (_GET if request.method == "GET" else _POST):
        return Response(status=400)
    if op.startswith("worldbattle."):
        mode = os.getenv(_PREFIX + "WORLDBATTLE_MODE", "maintenance").strip().lower()
        return Response(status=502 if mode in ("maintenance", "502") else 503)
    if op == "account.createdata":
        pid = request.body.strip(b"\0").strip()
        if not pid.isdigit() or len(pid) > 10 or int(pid) > 0xFFFFFFFF:
            return _reply(3)
        gsid = game_sync_id(int(pid))
        rom = lang = None
    if not valid_id(gsid):
        return _reply(
            8
            if op in ("account.create.upload", "account.playstatus", "savedata.getbw")
            else 1
        )
    values = {
        "gsid": gsid,
        "owner": owner,
        "rom": rom,
        "lang": lang,
        "dream": dream,
        "body": request.body,
    }
    if op in ("account.create.upload", "account.createdata"):
        sleeping = op == "account.create.upload"
        created = db.scalar(
            text("""
            INSERT INTO dwc.pkmn_gamesync_players
              (gsid, owner_id, rom_code, language_code, dream_world, status, uploaded_save)
            VALUES (:gsid,:owner,:rom,:lang,:dream,:status,:body)
            ON CONFLICT DO NOTHING RETURNING gsid
        """),
            {
                **values,
                "status": int(sleeping),
                "body": request.body if sleeping else None,
            },
        )
        return _reply(0 if created else 2)
    # Hold the player row until the handler transaction commits so that a competing
    # upload observes the new status before evaluating the overwrite policy.
    player = (
        db.execute(
            text("""
        SELECT * FROM dwc.pkmn_gamesync_players
        WHERE gsid=:gsid AND owner_id=:owner FOR UPDATE
    """),
            values,
        )
        .mappings()
        .first()
    )
    if player is None:
        return _reply(8 if op in ("account.playstatus", "savedata.getbw") else 1)
    if op == "account.playstatus":
        return _reply(0, struct.pack("<H", player.status))
    if op == "sleepily.bitlist":
        bitlist = player.sleepy_bitlist
        if bitlist is None:
            try:
                bitlist = bytes.fromhex(os.getenv(_PREFIX + "SLEEPY_BITLIST_HEX", ""))
            except ValueError:
                return Response(status=503)
        return (
            _reply(0, bytes(bitlist)) if len(bitlist) == 128 else Response(status=503)
        )
    if op == "savedata.download":
        return _reply(
            0, bytes(player.download_payload or b"") if player.status else b""
        )
    if op == "savedata.getbw":
        if player.rom_code not in (20, 21, 22, 23) or player.language_code not in (
            1,
            2,
            3,
            4,
            5,
            7,
            8,
        ):
            return _reply(5)
        if player.rom_code in (22, 23):
            return _reply(10)
        payload = player.memory_link_payload
        if payload is None:
            payload = player.uploaded_save
        return _reply(0, bytes(payload)) if payload is not None else _reply(5)
    if op == "savedata.download.finish":
        db.execute(
            text("""
            UPDATE dwc.pkmn_gamesync_players SET status=0, updated_at=now(),
              download_payload=CASE WHEN :clear THEN NULL ELSE download_payload END
            WHERE gsid=:gsid AND owner_id=:owner
        """),
            {**values, "clear": _enabled("CLEAR_DOWNLOAD_PAYLOAD_ON_WAKE", True)},
        )
        return _reply()
    if player.status and not _enabled("ALLOW_OVERWRITE_UPLOADED_SAVE"):
        return _reply(1)
    if not _enabled("ALLOW_PLAYER_VERSION_MISMATCH") and any(
        old is not None and new is not None and old != new
        for old, new in ((player.rom_code, rom), (player.language_code, lang))
    ):
        return _reply(1)
    db.execute(
        text("""
        UPDATE dwc.pkmn_gamesync_players SET status=1, updated_at=now(), uploaded_save=:body,
          dream_world=:dream, rom_code=coalesce(:rom,rom_code), language_code=coalesce(:lang,language_code)
        WHERE gsid=:gsid AND owner_id=:owner
    """),
        values,
    )
    return _reply()
