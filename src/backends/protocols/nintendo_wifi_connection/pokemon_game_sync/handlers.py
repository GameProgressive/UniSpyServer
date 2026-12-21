"""Gen V Game Sync sessions, account registration and save synchronization."""

import hashlib

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_game_sync_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon_game_sync_results import (
    PokemonGameSyncResult,
)
from core.settings import runtime_options

from . import data as storage
from .requests import PokemonGameSyncRequest
from .responses import PokemonGameSyncResponse

_PREFIX = "UNISPY_PKMN_GAMESYNC_"


def issue_session(db: Session, owner_id: str, token: str, ttl: int = 300) -> str:
    """Obtain a short-lived Game Sync credential for a verified owner."""
    if not owner_id.strip() or not 0 < ttl <= 86400:
        raise ValueError("Invalid owner or session lifetime")
    if not token:
        raise ValueError("Missing session token")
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


def _reply(outcome: str = "ok", payload: bytes = b"") -> PokemonGameSyncResult:
    return PokemonGameSyncResult(
        body=payload,
        sync_outcome=outcome,
    )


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
        if not request.sync_action:
            return PokemonGameSyncResult(status=400)
        gsid, token, op = request.gsid, request.session_token, request.sync_action
        rom, lang, dream = request.rom, request.language, request.dream
        owner = storage.select_pkmn_gamesync_sessions(
            db, {"digest": hashlib.sha256(token.encode()).digest()}
        )
        if owner is None:
            return PokemonGameSyncResult(status=401)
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
            pid = request.pid
            if pid is None or not 0 <= pid <= 0xFFFFFFFF:
                return _reply("invalid_pid")
            rom = lang = None
        if not gsid:
            return _reply("missing_id")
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
            return _reply("ok" if created else "duplicate")
        # Hold the player row until the handler transaction commits so that a competing
        # upload observes the new status before evaluating the overwrite policy.
        player = storage.select_pkmn_gamesync_players(db, values).mappings().first()
        if player is None:
            return _reply("unknown_player")
        if op == "account.playstatus":
            return _reply().model_copy(update={"player_status": player.status})
        if op == "sleepily.bitlist":
            return PokemonGameSyncResult(
                sync_outcome="ok",
                bitlist=True,
                body=bytes(player.sleepy_bitlist or b""),
                default_bits=runtime_options.get(_PREFIX + "SLEEPY_BITLIST_HEX", "")
                if player.sleepy_bitlist is None
                else None,
            )
        if op == "savedata.download":
            return _reply(
                "ok", bytes(player.download_payload or b"") if player.status else b""
            )
        if op == "savedata.getbw":
            payload = player.memory_link_payload
            if payload is None:
                payload = player.uploaded_save
            result = (
                _reply("ok", bytes(payload))
                if payload is not None
                else _reply("unavailable")
            )
            return result.model_copy(
                update={
                    "source_rom": player.rom_code,
                    "source_language": player.language_code,
                    "memory_link": True,
                }
            )
        if op == "savedata.download.finish":
            storage.update_pkmn_gamesync_players_handle(
                db,
                {**values, "clear": _enabled("CLEAR_DOWNLOAD_PAYLOAD_ON_WAKE", True)},
            )
            return _reply()
        if player.status and not _enabled("ALLOW_OVERWRITE_UPLOADED_SAVE"):
            return _reply("missing")
        if not _enabled("ALLOW_PLAYER_VERSION_MISMATCH") and any(
            old is not None and new is not None and old != new
            for old, new in ((player.rom_code, rom), (player.language_code, lang))
        ):
            return _reply("missing")
        storage.update_pkmn_gamesync_players(db, values)
        return _reply()
