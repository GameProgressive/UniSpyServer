from .http import NintendoHttpResultBase


class PokemonGameSyncResult(NintendoHttpResultBase):
    """Backend result for pokemon game sync."""

    bitlist: bool = False
    default_bits: str | None = None
    sync_code: int | None = None
    player_status: int | None = None
