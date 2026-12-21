from .http import NintendoHttpResultBase


class PokemonGlobalTerminalResult(NintendoHttpResultBase):
    """Backend result for pokemon global terminal."""

    error: bool = False
    sequence: int | None = None
    serial: int | None = None
    video: tuple[int, int, bytes, bytes] | None = None
    items: list[tuple[int, int | None, int, bytes]] | None = None
    types: list[int] | None = None
    groups: list[tuple[int, bool, list[dict[int, int]]]] = []
