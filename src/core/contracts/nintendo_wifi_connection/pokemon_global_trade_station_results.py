from .http import NintendoHttpResultBase


class PokemonGTSResult(NintendoHttpResultBase):
    notice: str | None = None
    wrapper_error: bool = False
    """Backend result for pokemon global trade station."""

    battle: tuple[int, list[bytes], list[bytes]] | None = None
    trade: tuple[int, bytes, bytes, int] | None = None
    search_generation: int | None = None
    offers: list[bytes] = []
    outcome: int | None = None
    profile_special: bool | None = None
