from .http import NintendoHttpResultBase


class PokemonGameSyncResult(NintendoHttpResultBase):
    """Backend result for pokemon game sync."""

    memory_link: bool = False
    source_rom: int | None = None
    source_language: int | None = None
    bitlist: bool = False
    default_bits: str | None = None
    sync_outcome: str | None = None
    player_status: int | None = None
