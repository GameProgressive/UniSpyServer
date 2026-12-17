"""Gen V Game Sync sessions, account registration and save synchronization."""

from core.settings import runtime_options
import binascii
import hashlib
import hmac
import secrets
import struct

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_game_sync_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon_game_sync_results import (
    PokemonGameSyncResult,
)

from . import data as storage
from .requests import PokemonGameSyncRequest
from .responses import PokemonGameSyncResponse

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
    storage.delete_pkmn_gamesync_sessions(db)
    storage.insert_pkmn_gamesync_sessions(
        db,
        {
            "owner": owner_id,
            "digest": hashlib.sha256(token.encode()).digest(),
            "ttl": ttl,
        },
    )
    return token


def _enabled(name: str, default: bool = False) -> bool:
    return runtime_options.get(_PREFIX + name, str(default)).strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _reply(code: int = 0, payload: bytes = b"") -> PokemonGameSyncResult:
    return PokemonGameSyncResult(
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


class PokemonGameSyncHandler(HandlerBase[PokemonGameSyncRequest]):
    _request: PokemonGameSyncRequest
    _result: PokemonGameSyncResult
    response: PokemonGameSyncResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = PokemonGameSyncResult(status=self._error)
            return
        if self._request.data.path == "/" and self._request.data.method in (
            "GET",
            "HEAD",
        ):
            self._result = PokemonGameSyncResult(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
            return
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.PokemonGameSyncRequest
    ) -> PokemonGameSyncResult:
        if request.path != "/dsio/gw":
            return PokemonGameSyncResult(status=404)
        if request.method not in ("GET", "POST"):
            return PokemonGameSyncResult(status=405)
        expected = runtime_options.get(_PREFIX + "BASIC_AUTH_HEADER")
        if (
            not expected
            or not expected.startswith("Basic ")
            or not expected[6:].strip()
        ):
            return PokemonGameSyncResult(status=503)
        if not hmac.compare_digest(
            request.headers.get("authorization", "").encode(), expected.encode()
        ):
            return PokemonGameSyncResult(status=401)
        try:
            params = request.command.parameters()
            query = dict(params)
            if len(query) != len(params):
                return PokemonGameSyncResult(status=400)
            gsid = query["gsid"].strip().upper()
            token = query["tok"]
            op = query["p"]
            rom = _number(query.get("rom"))
            lang = _number(query.get("langcode"))
            dream = _number(query.get("dreamw", "1"))
        except (KeyError, ValueError):
            return PokemonGameSyncResult(status=400)
        owner = storage.select_pkmn_gamesync_sessions(
            db, {"digest": hashlib.sha256(token.encode()).digest()}
        )
        if owner is None:
            return PokemonGameSyncResult(status=401)
        if op not in (_GET if request.method == "GET" else _POST):
            return PokemonGameSyncResult(status=400)
        if op.startswith("worldbattle."):
            mode = (
                runtime_options.get(_PREFIX + "WORLDBATTLE_MODE", "maintenance")
                .strip()
                .lower()
            )
            return PokemonGameSyncResult(
                status=502 if mode in ("maintenance", "502") else 503
            )
        if op == "account.createdata":
            pid = request.command.pid
            if pid is None or not 0 <= pid <= 0xFFFFFFFF:
                return _reply(3)
            gsid = game_sync_id(int(pid))
            rom = lang = None
        if not valid_id(gsid):
            return _reply(
                8
                if op
                in ("account.create.upload", "account.playstatus", "savedata.getbw")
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
            created = storage.insert_pkmn_gamesync_players(
                db,
                {
                    **values,
                    "status": int(sleeping),
                    "body": request.body if sleeping else None,
                },
            )
            return _reply(0 if created else 2)
        # Hold the player row until the handler transaction commits so that a competing
        # upload observes the new status before evaluating the overwrite policy.
        player = storage.select_pkmn_gamesync_players(db, values).mappings().first()
        if player is None:
            return _reply(8 if op in ("account.playstatus", "savedata.getbw") else 1)
        if op == "account.playstatus":
            return _reply(0, struct.pack("<H", player.status))
        if op == "sleepily.bitlist":
            bitlist = player.sleepy_bitlist
            if bitlist is None:
                try:
                    bitlist = bytes.fromhex(
                        runtime_options.get(_PREFIX + "SLEEPY_BITLIST_HEX", "")
                    )
                except ValueError:
                    return PokemonGameSyncResult(status=503)
            return (
                _reply(0, bytes(bitlist))
                if len(bitlist) == 128
                else PokemonGameSyncResult(status=503)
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
            storage.update_pkmn_gamesync_players_handle(
                db,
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
        storage.update_pkmn_gamesync_players(db, values)
        return _reply()
