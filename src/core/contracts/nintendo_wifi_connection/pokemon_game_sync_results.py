from .http import NintendoHttpResultBase


class PokemonGameSyncResult(NintendoHttpResultBase):
    """Backend result for pokemon game sync."""

    sync_code: int | None = None
    player_status: int | None = None
